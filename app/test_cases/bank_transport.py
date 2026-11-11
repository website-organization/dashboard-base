import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.bank_client import AqBankingClient
from app.bank_errors import BankAuthorizationRequired, BankConfigurationError, BankProviderError
from app.test_cases.bank_fixtures import BankConfigurationCase

versions = b"AqBanking: 6.9.2.0\nGwenhywfar: 5.14.1.0\n"


class BankTransportCases(BankConfigurationCase):
    def setUp(self):
        super().setUp()
        self.configuration["directory"] = self.directory
        self.output, self.diagnostics, self.code = versions, b"", 0
        self.child = SimpleNamespace(pid=999999, wait=Mock(), returncode=0)
        boundary = patch("app.bank_client.subprocess.Popen", side_effect=self.start)
        self.launch = boundary.start()
        self.addCleanup(boundary.stop)
        boundary = patch("app.bank_client.os.killpg")
        self.kill = boundary.start()
        self.addCleanup(boundary.stop)

    def start(self, command, **options):
        options["stdout"].write(self.output)
        options["stderr"].write(self.diagnostics)
        self.child.returncode = self.code
        return self.child

    def test_bank_child_requires_pinned_versions_and_excludes_pin_from_initial_probe(self):
        client = AqBankingClient(self.configuration)
        command = self.launch.call_args.args[0]
        self.assertEqual(command[-1], "versions")
        self.assertFalse(any(argument.startswith("--pinfile=") for argument in command))
        self.assertEqual(client.command[-1], "--pinfile=" + self.configuration["pin_file"])
        self.assertEqual(client.environment["HOME"], str(self.directory.parent))
        self.assertEqual(set(client.environment), {"PATH", "LD_LIBRARY_PATH", "HOME", "LANG"})
        options = self.launch.call_args.kwargs
        self.assertEqual((options["cwd"], options["umask"], options["stdin"]), (self.directory, 0o077, subprocess.DEVNULL))
        self.assertTrue(options["start_new_session"])
        for value in [b"", versions.replace(b"6.9.2.0", b"6.9.1.0"), versions.replace(b"5.14.1.0", b"5.14.0.0")]:
            self.output = value
            with self.subTest(output=value), self.assertRaises(BankConfigurationError):
                AqBankingClient(self.configuration)

    def test_bank_child_maps_explicit_authorization_codes_and_hides_diagnostics(self):
        client = AqBankingClient(self.configuration)
        self.code = 4
        for text, expected in [
            (b"9340 private test", BankAuthorizationRequired),
            (b"9910", BankAuthorizationRequired),
            (b"9930", BankAuthorizationRequired),
            (b"9931", BankAuthorizationRequired),
            (b"9941", BankAuthorizationRequired),
            (b"9942", BankAuthorizationRequired),
            (b"9943", BankAuthorizationRequired),
            (b"9951", BankAuthorizationRequired),
            (b"INVALID PIN", BankAuthorizationRequired),
            (b"tan erforderlich", BankAuthorizationRequired),
            (b"9010 signature private test", BankProviderError),
            (b"193400 private test", BankProviderError),
        ]:
            self.diagnostics = text
            with self.subTest(diagnostic=text), self.assertRaises(expected) as raised:
                client.run(["own-test"])
            self.assertNotIn("private test", str(raised.exception))
        self.kill.assert_not_called()

    def test_bank_child_timeout_interrupt_and_os_failure_clean_up_only_own_process(self):
        client = AqBankingClient(self.configuration)
        for error, expected in [
            (subprocess.TimeoutExpired("own", 17), BankProviderError),
            (KeyboardInterrupt(), KeyboardInterrupt),
            (OSError(), BankProviderError),
        ]:
            self.kill.reset_mock()
            self.child.wait.reset_mock(side_effect=True)
            self.child.wait.side_effect = [error, None]
            with self.subTest(error=type(error).__name__), self.assertRaises(expected):
                client.run(["own-test"])
            self.kill.assert_called_once_with(self.child.pid, 9)
            self.assertEqual(self.child.wait.call_args_list[0].kwargs, {"timeout": 17})
            self.assertEqual(self.child.wait.call_args_list[1].kwargs, {"timeout": 5})
        self.child.wait.side_effect = None
        self.output = b"x" * 65538
        self.assertEqual(len(client.run(["own-test"])), 65537)
