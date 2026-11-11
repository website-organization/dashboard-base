import json
from copy import deepcopy
from datetime import timedelta

from app.domain_receipts import DomainReceiptError
from app.test_cases.receipt_support import ReceiptCase


class DomainReceiptCases(ReceiptCase):
    def test_receipt_success_absence_removed_and_failed_are_distinct(self):
        self.assertIsNone(self.read())
        self.write()
        original = deepcopy(self.receipt)
        self.assertEqual(self.read(), self.receipt)
        self.assertEqual(json.loads(self.path.read_text()), original)
        self.write({**self.receipt, "status": "REMOVED"})
        self.assertIsNone(self.read())
        self.write({**self.receipt, "status": "FAILED"})
        with self.assertRaisesRegex(DomainReceiptError, "gewünschte Route"):
            self.read()

    def test_receipt_binds_every_identity_and_rejects_invalid_structures(self):
        for changes in [
            {"version": True},
            {"version": 2},
            {"owner": "c" * 64},
            {"generation": True},
            {"generation": 2},
            {"record_sha256": "0" * 64},
            {"hostname": "foreign.example.org"},
            {"enabled": 0},
            {"applied_commit": "A" * 40},
            {"applied_commit": "b" * 39},
            {"status": "UNKNOWN"},
        ]:
            with self.subTest(changes=changes):
                self.write({**self.receipt, **changes})
                self.assertIsNone(self.read())
        for value in [[], "text", 1, {**self.receipt, "observed_at": None}, {**self.receipt, "status": []}]:
            with self.subTest(value=value):
                self.write(value)
                with self.assertRaises(DomainReceiptError):
                    self.read()
        for content in ["{", '{"generation":1,"generation":1}', '{"version":1}']:
            with self.subTest(content=content):
                self.path.write_text(content)
                with self.assertRaises(DomainReceiptError):
                    self.read()
        self.path.write_bytes(b"\xff")
        with self.assertRaises(DomainReceiptError):
            self.read()

    def test_receipt_freshness_at_exact_age_and_future_tolerance(self):
        for seconds, expected in [(-301, False), (-300, True), (-299, True), (0, True), (4, True), (5, True), (6, False)]:
            with self.subTest(seconds=seconds):
                self.write({**self.receipt, "observed_at": (self.now + timedelta(seconds=seconds)).isoformat()})
                self.assertEqual(self.read() is not None, expected)
        self.write({**self.receipt, "observed_at": self.now.replace(tzinfo=None).isoformat()})
        self.assertIsNone(self.read())
        self.write({**self.receipt, "observed_at": "not-a-date"})
        with self.assertRaises(DomainReceiptError):
            self.read()

    def test_receipt_requires_trusted_root_owner_and_private_writes(self):
        self.write()
        for mode in [0o702, 0o720, 0o777]:
            try:
                self.root.chmod(mode)
                with self.subTest(mode=mode), self.assertRaises(DomainReceiptError):
                    self.read()
            finally:
                self.root.chmod(0o700)
        for owner in [None, True, str(self.path.stat().st_uid), self.path.stat().st_uid + 1]:
            with self.subTest(owner=owner):
                self.application.config["WEBSITE_DOMAIN_RECEIPT_UID"] = owner
                with self.assertRaises(DomainReceiptError):
                    self.read()
        self.application.config["WEBSITE_DOMAIN_RECEIPT_UID"] = self.path.stat().st_uid
        link = self.root / "own-root-link"
        link.symlink_to(self.root, target_is_directory=True)
        self.application.config["WEBSITE_DOMAIN_STATUS_DIRECTORY"] = str(link)
        with self.assertRaises(DomainReceiptError):
            self.read()
