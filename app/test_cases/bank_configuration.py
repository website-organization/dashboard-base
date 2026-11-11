import json
from datetime import date, timedelta
from unittest.mock import patch

from app.bank_configuration import banking_configuration, protected_file
from app.bank_errors import BankConfigurationError
from app.test_cases.bank_fixtures import BankConfigurationCase


class BankConfigurationCases(BankConfigurationCase):
    def test_bank_configuration_normalizes_owned_private_paths_and_preserves_input(self):
        original = json.dumps(self.configuration, sort_keys=True)
        actual = banking_configuration()
        self.assertEqual(actual, {**self.configuration, "directory": self.directory.resolve(), "first_date": date.today()})
        self.assertEqual(json.dumps(self.configuration, sort_keys=True), original)
        self.configuration["pin_file"] = None
        self.save()
        self.assertIsNone(banking_configuration()["pin_file"])

    def test_bank_configuration_identifier_interval_and_date_have_exact_boundaries(self):
        for key, values in {
            "account_id": [(0, False), (1, True), (2147483647, True), (2147483648, False), (True, False), ("1", False)],
            "interval_seconds": [(299, False), (300, True), (301, True), (86399, True), (86400, True), (86401, False), (True, False)],
            "first_date": [(date.today().isoformat(), True), ((date.today() + timedelta(days=1)).isoformat(), False), (None, False)],
        }.items():
            for value, accepted in values:
                self.save({**self.configuration, key: value})
                with self.subTest(field=key, value=value):
                    if accepted:
                        self.assertIsNotNone(banking_configuration()[key])
                    else:
                        with self.assertRaises(BankConfigurationError):
                            banking_configuration()

    def test_bank_configuration_rejects_invalid_shape_iban_paths_and_foreign_directory(self):
        for value in [[], None, {}, {**self.configuration, "extra": True}]:
            self.save(value)
            with self.subTest(container=value), self.assertRaises(BankConfigurationError):
                banking_configuration()
        for key, value in [
            ("iban", "DE00370400440532013000"),
            ("iban", self.configuration["iban"].lower()),
            ("iban", []),
            ("directory", "relative"),
            ("directory", []),
            ("pin_file", "relative"),
            ("pin_file", []),
        ]:
            self.save({**self.configuration, key: value})
            with self.subTest(field=key, value=value), self.assertRaises(BankConfigurationError):
                banking_configuration()
        self.save()
        with (
            patch("app.bank_configuration.os.getuid", return_value=self.directory.stat().st_uid + 1),
            self.assertRaises(BankConfigurationError),
        ):
            banking_configuration()

    def test_bank_configuration_private_files_have_bounded_size_and_no_unsafe_permissions(self):
        for mode, accepted in [(0o600, True), (0o640, True), (0o660, False), (0o644, False), (0o700, False)]:
            self.pin_path.chmod(mode)
            with self.subTest(mode=oct(mode)):
                if accepted:
                    protected_file(self.pin_path)
                else:
                    with self.assertRaises(BankConfigurationError):
                        protected_file(self.pin_path)
        self.pin_path.chmod(0o600)
        for size in [65535, 65536, 65537]:
            self.pin_path.write_bytes(b"x" * size)
            with self.subTest(size=size):
                if size > 65536:
                    with self.assertRaises(BankConfigurationError):
                        protected_file(self.pin_path)
                else:
                    protected_file(self.pin_path)
        with self.assertRaises(BankConfigurationError):
            protected_file(self.directory)
        self.directory.chmod(0o750)
        with self.assertRaises(BankConfigurationError):
            banking_configuration()
        self.directory.chmod(0o700)
        link = self.directory / "linked"
        link.symlink_to(self.directory, target_is_directory=True)
        self.save({**self.configuration, "directory": str(link)})
        with self.assertRaises(BankConfigurationError):
            banking_configuration()

    def test_bank_configuration_missing_unreadable_or_malformed_source_fails_without_credentials(self):
        self.application.config["BANK_CONFIG_FILE"] = None
        with self.assertRaises(BankConfigurationError):
            banking_configuration()
        self.application.config["BANK_CONFIG_FILE"] = str(self.configuration_path)
        for content in [b"{", b"\xff", b"[]", b" " * 65537]:
            self.configuration_path.write_bytes(content)
            with self.subTest(content=content[:20]), self.assertRaises(BankConfigurationError):
                banking_configuration()
        self.configuration_path.unlink()
        with self.assertRaises(BankConfigurationError):
            banking_configuration()
