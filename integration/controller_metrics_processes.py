import json
import socketserver
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from app.controller_test_source import controller_module


class ActualControllerResourceCases(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-metrics-")))
        self.metrics = controller_module("hosting_metrics")
        self.resources = controller_module("hosting_resources")
        self.storage = self.root / "websites"
        release = self.storage / "own-site/releases" / ("000000000001-" + "a" * 40)
        release.mkdir(parents=True)
        (release / "index.html").write_text("Own isolated page")
        self.log = self.root / "requests.jsonl"
        self.log.write_text(json.dumps({"at": datetime.now(UTC).isoformat(), "status": 200, "seconds": 0.125}) + "\n")

    def origin(self, response):
        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                request = self.rfile.readline()
                while self.rfile.readline().strip():
                    pass
                self.server.request_lines.append(request)
                self.wfile.write(response)

        path = self.root / ("origin-" + str(len(list(self.root.glob("origin-*")))) + ".sock")
        server = socketserver.UnixStreamServer(str(path), Handler)
        server.request_lines = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(timeout=5)))
        return path, server

    def test_actual_linux_cpu_memory_network_filesystem_and_unix_http_measurement(self):
        path, server = self.origin(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
        collect = self.resources.collect_resources
        with patch.object(self.metrics, "collect_resources", side_effect=lambda interfaces: collect(interfaces, path, self.log)):
            value = self.metrics.collect_metrics("server1", "213.165.93.96", self.storage)
        self.assertEqual((value["version"], value["website_count"]), (2, 1))
        self.assertEqual(value["websites"], {"own-site": {"releases": ["000000000001-" + "a" * 40]}})
        self.assertGreater(value["resources"]["cpu"]["cores"], 0)
        self.assertGreater(value["resources"]["cpu"]["total_ticks"], value["resources"]["cpu"]["idle_ticks"])
        self.assertGreater(value["resources"]["memory"]["total_bytes"], 0)
        self.assertGreaterEqual(value["resources"]["memory"]["available_bytes"], 0)
        self.assertTrue(value["network"]["interfaces"])
        for field in ["rx_bytes", "tx_bytes"]:
            self.assertGreaterEqual(value["network"][field], 0)
        for field in ["rx_errors", "tx_errors", "rx_dropped", "tx_dropped"]:
            self.assertGreaterEqual(value["resources"]["network"][field], 0)
        self.assertTrue(0 <= value["used_bytes"] <= value["total_bytes"])
        self.assertTrue(0 <= value["free_bytes"] <= value["total_bytes"])
        self.assertEqual(value["resources"]["requests"]["requests"], 1)
        self.assertTrue(value["resources"]["requests"]["complete"])
        self.assertEqual(value["resources"]["origin"]["status"], 200)
        self.assertIsNone(value["resources"]["origin"]["error"])
        self.assertGreaterEqual(value["resources"]["origin"]["seconds"], 0)
        self.assertEqual(server.request_lines, [b"GET /__health HTTP/1.1\r\n"])
        self.assertEqual(value["boot_id"], Path("/proc/sys/kernel/random/boot_id").read_text().strip())

    def test_actual_unix_origin_failure_is_unknown_instead_of_healthy_zero(self):
        for response, expected in [(b"HTTP/1.1 503 Unavailable\r\nContent-Length: 0\r\n\r\n", 503), (b"own invalid http\r\n\r\n", None)]:
            with self.subTest(response=response):
                path, server = self.origin(response)
                value = self.resources.origin_health(path)
                self.assertEqual(value["status"], expected)
                if expected is None:
                    self.assertEqual((value["seconds"], value["error"]), (None, "BadStatusLine"))
                else:
                    self.assertIsNone(value["error"])
                self.assertEqual(server.request_lines, [b"GET /__health HTTP/1.1\r\n"])
        value = self.resources.origin_health(self.root / "missing.sock")
        self.assertEqual(value, {"status": None, "seconds": None, "error": "FileNotFoundError"})

    def test_failed_kernel_measurements_never_replace_previous_measurement_with_zero(self):
        destination = self.root / "measurement.json"
        self.metrics.write_metrics(destination, {"own": "previous"})
        original = destination.read_bytes()
        read = Path.read_text
        samples = [
            ("/proc/stat", OSError("Own unavailable CPU"), OSError),
            ("/proc/meminfo", "MemTotal: not-a-number kB\n", ValueError),
            ("/proc/meminfo", "MemTotal: 1 kB\n", KeyError),
            ("/proc/net/route", "Iface Destination Gateway Flags\n", ValueError),
            ("/proc/net/route", "Iface Destination Gateway Flags\nlo 00000000 00000000 0001\n", ValueError),
        ]
        for filename, replacement, error in samples:

            def kernel_file(path, *arguments, filename=filename, replacement=replacement, **keywords):
                if str(path) == filename:
                    if isinstance(replacement, Exception):
                        raise replacement
                    return replacement
                return read(path, *arguments, **keywords)

            with (
                self.subTest(kernel_file=filename, failure=error.__name__),
                patch.object(Path, "read_text", kernel_file),
                self.assertRaises(error),
            ):
                self.metrics.write_metrics(destination, self.metrics.collect_metrics("server1", "213.165.93.96", self.storage))
            self.assertEqual(destination.read_bytes(), original)

    def test_missing_network_counters_raise_but_unknown_link_speed_stays_explicit(self):
        read = Path.read_text
        interfaces = self.metrics.network_counters()["interfaces"]
        for suffix in ["/rx_bytes", "/statistics/rx_errors", "/speed"]:

            def missing_counter(path, *arguments, suffix=suffix, **keywords):
                if str(path).startswith("/sys/class/net/") and str(path).endswith(suffix):
                    raise OSError("Own unavailable network counter")
                return read(path, *arguments, **keywords)

            with self.subTest(suffix=suffix), patch.object(Path, "read_text", missing_counter):
                if suffix == "/rx_bytes":
                    with self.assertRaises(OSError):
                        self.metrics.network_counters()
                elif suffix == "/speed":
                    self.assertIsNone(self.resources.network_health(interfaces)["reported_link_bps"])
                else:
                    with self.assertRaises(OSError):
                        self.resources.network_health(interfaces)
