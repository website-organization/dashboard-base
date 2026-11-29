import os
import re
import signal
import socket
import subprocess
import time
from contextlib import suppress
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

frontends = [("admin", 5173), ("freelancer", 5174)]
opener = build_opener(ProxyHandler({}))


def frontend_ready(name, port):
    title = re.search(r"<title>[^<]+</title>", Path(f"frontends/{name}/index.html").read_text())
    if title is None:
        raise ValueError(f"Frontend {name} besitzt keinen Seitentitel")
    try:
        with opener.open(f"http://127.0.0.1:{port}/", timeout=1) as response:
            content = response.read(1024 * 1024).decode("utf-8")
            return response.status == 200 and title[0] in content and "/@vite/client" in content
    except (URLError, OSError, UnicodeError):
        return False


def port_occupied(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def stop_frontends(processes):
    for process in processes:
        if process.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def stop_requested(*_):
    raise KeyboardInterrupt


def main():
    processes = []
    signal.signal(signal.SIGTERM, stop_requested)
    try:
        for name, port in frontends:
            if frontend_ready(name, port):
                print(f"{name}: läuft bereits auf http://localhost:{port}", flush=True)
                continue
            if port_occupied(port):
                raise RuntimeError(f"Port {port} ist durch einen anderen Dienst belegt")
            processes.append(subprocess.Popen(["just", f"vite-{name}"], start_new_session=True))
        deadline = time.monotonic() + 30
        while not all(frontend_ready(name, port) for name, port in frontends):
            if any(process.poll() is not None for process in processes) or time.monotonic() >= deadline:
                raise RuntimeError("Lokale Frontends konnten nicht vollständig starten")
            time.sleep(0.25)
        print("Admin: http://localhost:5173 · Freelancer: http://localhost:5174", flush=True)
        if processes:
            print("Strg+C beendet die hier gestarteten Frontends. Datenbank und Docker laufen weiter.", flush=True)
        while processes:
            if any(process.poll() is not None for process in processes):
                raise RuntimeError("Ein lokales Frontend wurde unerwartet beendet")
            time.sleep(0.5)
        return 0
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(str(error), flush=True)
        return 1
    finally:
        stop_frontends(processes)


if __name__ == "__main__":
    raise SystemExit(main())
