import json
import os
import socket
import subprocess
import sys

from app.domain_receipts import DomainReceiptError
from app.test_cases.receipt_support import ReceiptCase


class DomainReceiptFilesystemCases(ReceiptCase):
    def test_receipt_byte_limit_permissions_links_and_file_types(self):
        content = json.dumps(self.receipt)
        for size in [4095, 4096, 4097]:
            with self.subTest(size=size):
                self.path.write_text(content + " " * (size - len(content)))
                self.path.chmod(0o600)
                if size > 4096:
                    with self.assertRaises(DomainReceiptError):
                        self.read()
                else:
                    self.assertEqual(self.read(), self.receipt)
        for mode in [0o602, 0o620, 0o666]:
            self.write()
            self.path.chmod(mode)
            with self.subTest(mode=mode), self.assertRaises(DomainReceiptError):
                self.read()
        self.path.unlink()
        other = self.root / "own-other.json"
        other.write_text(content)
        other.chmod(0o600)
        self.path.symlink_to(other)
        with self.assertRaises(DomainReceiptError):
            self.read()
        self.assertEqual(other.read_text(), content)
        self.path.unlink()
        self.path.mkdir(mode=0o700)
        with self.assertRaises(DomainReceiptError):
            self.read()

    def test_fifo_is_rejected_without_waiting_for_a_writer(self):
        os.mkfifo(self.path, mode=0o600)
        source = """
import json,os,sys
from flask import Flask
from app.domain_receipts import deployment_receipt,DomainReceiptError
application=Flask(__name__)
application.config.update(WEBSITE_DOMAIN_STATUS_DIRECTORY=sys.argv[1],WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())
with application.app_context():
 try:
  deployment_receipt(sys.argv[2],json.loads(sys.argv[3]))
 except DomainReceiptError:
  print('NONREGULAR_REJECTED')
 else:
  raise RuntimeError('FIFO must not be accepted')
"""
        result = subprocess.run(
            [sys.executable, "-c", source, str(self.root), self.owner, json.dumps(self.record)],
            env={"PATH": os.defpath, "LANG": "C.UTF-8"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "NONREGULAR_REJECTED")
        self.assertEqual(result.stderr, "")

    def test_socket_and_repeated_invalid_reads_leave_no_descriptors(self):
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(str(self.path))
            with self.assertRaises(DomainReceiptError):
                self.read()
        self.path.unlink()
        self.path.write_text("{invalid-json")
        self.path.chmod(0o600)
        directory = "/proc/self/fd"
        before = len(os.listdir(directory))
        for attempt in range(32):
            with self.subTest(attempt=attempt), self.assertRaises(DomainReceiptError):
                self.read()
        self.assertEqual(len(os.listdir(directory)), before)
