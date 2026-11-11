import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


class ProbeProcessCase(unittest.TestCase):
    def setUp(self):
        self.url = "https://own-probe.example.invalid/"
        self.process = SimpleNamespace(pid=999999, returncode=0, communicate=Mock(), wait=Mock())
        self.launch = self.enterContext(patch(self.module + ".subprocess.Popen", return_value=self.process))
        self.kill = self.enterContext(patch(self.module + ".os.killpg"))
        self.enterContext(
            patch.dict(
                "os.environ",
                {"PATH": "/own/bin", "LANG": "own", "SSL_CERT_FILE": "/own/cert", "SSL_CERT_DIR": "/own/certs", "OWN_SECRET": "not-forwarded"},
                clear=True,
            )
        )

    def output(self, value, size=None):
        content = json.dumps(value).encode()
        self.process.communicate.return_value = (content if size is None else content + b" " * (size - len(content)), None)

    def assert_transport(self, module, body, timeout):
        self.assertEqual(self.launch.call_args.args[0][1:], ["-m", module])
        options = self.launch.call_args.kwargs
        self.assertTrue(options["start_new_session"])
        self.assertEqual((options["stdin"], options["stdout"], options["stderr"]), (subprocess.PIPE, subprocess.PIPE, subprocess.DEVNULL))
        self.assertEqual(options["env"], {"PATH": "/own/bin", "LANG": "C.UTF-8", "SSL_CERT_FILE": "/own/cert", "SSL_CERT_DIR": "/own/certs"})
        self.assertEqual(json.loads(self.process.communicate.call_args.args[0]), body)
        self.assertEqual(self.process.communicate.call_args.kwargs["timeout"], timeout)
        self.kill.assert_not_called()
