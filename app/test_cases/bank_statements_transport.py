from datetime import date
from pathlib import Path
from unittest.mock import patch

from app.bank_client import AqBankingClient
from app.bank_errors import BankConfigurationError, BankProviderError
from app.test_cases.bank_fixtures import BankConfigurationCase
from app.test_cases.bank_transport import versions


class BankStatementTransportCases(BankConfigurationCase):
    def setUp(self):
        super().setUp()
        self.configuration["directory"] = self.directory
        self.account = b"IBAN\n" + self.configuration["iban"].encode() + b"\n"
        self.missing, self.large, self.fail, self.paths, self.commands = None, None, None, [], []
        boundary = patch.object(AqBankingClient, "run", side_effect=self.run_command)
        self.transport = boundary.start()
        self.addCleanup(boundary.stop)
        self.bank = AqBankingClient(self.configuration)

    def run_command(self, command):
        self.commands.append(command)
        if command == ["versions"]:
            return versions
        if command[0] == "listaccounts":
            return self.account
        output = next(value.split("=", 1)[1] for value in command if value.startswith("--ctxfile=" if command[0] == "request" else "--outfile="))
        path = Path(output)
        self.paths.append(path)
        self.assertEqual(path.parent.stat().st_mode & 0o077, 0)
        if self.fail == command[0]:
            raise BankProviderError("Own controlled provider error")
        if self.missing != command[0]:
            path.write_bytes(b"x" * (16 * 1024 * 1024 + 1) if self.large == command[0] else b"own-context" if command[0] == "request" else b"own-xml")
        return b""

    def test_bank_statements_bind_account_and_exact_dates_to_private_temporary_export(self):
        self.assertEqual(self.bank.statements(date(2026, 2, 28), date(2026, 3, 1)), b"own-xml")
        request, export = self.commands[-2:]
        self.assertEqual(request[0:3], ["request", "--transactions", "--aid=1"])
        self.assertIn("--fromdate=20260228", request)
        self.assertIn("--todate=20260301", request)
        self.assertIn("--transactiontype=statement", export)
        self.assertIn("--exporter=xmldb", export)
        self.assertTrue(all(not path.parent.exists() for path in self.paths))

    def test_bank_statements_foreign_or_ambiguous_account_never_requests_transactions(self):
        for account in [b"", b"IBAN\nFOREIGN\n", self.account + b"OTHER\n", self.configuration["iban"].encode()]:
            self.account = account
            self.commands.clear()
            with self.subTest(account=account), self.assertRaises(BankConfigurationError):
                self.bank.statements(date(2026, 1, 1), date(2026, 1, 2))
            self.assertEqual(len(self.commands), 1)

    def test_bank_statements_missing_oversized_or_failed_export_cleans_all_temporary_paths(self):
        for phase in ["request", "export"]:
            for fault in ["missing", "large", "fail"]:
                self.paths.clear()
                self.missing, self.large, self.fail = None, None, None
                setattr(self, fault, phase)
                with self.subTest(phase=phase, fault=fault), self.assertRaises(BankProviderError):
                    self.bank.statements(date(2026, 1, 1), date(2026, 1, 2))
                self.assertTrue(self.paths)
                self.assertTrue(all(not path.parent.exists() for path in self.paths))
