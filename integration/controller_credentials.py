import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from app.controller_test_source import controller_module


class ActualControllerCredentialCases(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-credentials-")))
        self.credentials = controller_module("domain_git_credentials")
        self.prepare = controller_module("domain_prepare")
        self.path = self.root / "inert.json"
        self.value = {"username": "own-user", "token": "own_test_only_" + "a" * 24}
        self.path.write_text(json.dumps(self.value))
        self.path.chmod(0o600)
        self.query = "protocol=https\nhost=github.com\npath=website-organization/bievjucs-websites-devops.git\n\n"

    def test_real_private_credential_file_remains_bound_to_exact_repo_and_rejects_untrusted_files(self):
        expected = "username=own-user\npassword=" + self.value["token"] + "\n\n"
        self.assertEqual(self.credentials.credential_response(self.path, "get", self.query), expected)
        for query in [
            self.query.replace("https", "http"),
            self.query.replace("github.com", "other.example.org"),
            self.query.replace("bievjucs-websites-devops.git", "dashboard-base.git"),
            self.query.replace("\n\n", "\nusername=another-user\n\n"),
            self.query.replace("host=github.com", "host=github.com\nhost=github.com"),
        ]:
            with self.subTest(query=query):
                self.assertEqual(self.credentials.credential_response(self.path, "get", query), "")
        for operation in ["store", "erase"]:
            self.assertEqual(self.credentials.credential_response(self.path, operation, self.query), "")
        linked = self.root / "linked.json"
        linked.symlink_to(self.path)
        with self.assertRaises(ValueError):
            self.credentials.credential_response(linked, "get", self.query)
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.credentials.credential_response(self.path, "get", self.query)
        self.path.chmod(0o600)
        uid = os.geteuid()
        with patch.object(self.credentials.os, "geteuid", return_value=uid + 1), self.assertRaises(ValueError):
            self.credentials.credential_response(self.path, "get", self.query)
        self.assertEqual(json.loads(self.path.read_text()), self.value)

    def test_runtime_private_file_has_exact_owner_mode_and_failed_replace_preserves_previous_content(self):
        identity = SimpleNamespace(pw_uid=os.geteuid(), pw_gid=os.getegid())
        self.prepare.private_file(self.root, "runtime.json", "own inert runtime value", identity)
        destination = self.root / "runtime.json"
        self.assertEqual(
            (destination.stat().st_uid, destination.stat().st_gid, destination.stat().st_mode & 0o777), (identity.pw_uid, identity.pw_gid, 0o600)
        )
        with patch.object(self.prepare.os, "replace", side_effect=OSError("Own credential replace failure")), self.assertRaises(OSError):
            self.prepare.private_file(self.root, "runtime.json", "own replacement", identity)
        self.assertEqual(destination.read_text(), "own inert runtime value")
        self.assertEqual(list(self.root.glob(".credential-*")), [])
        wrong_identity = SimpleNamespace(pw_uid=identity.pw_uid + 1, pw_gid=identity.pw_gid)
        with self.assertRaises(ValueError):
            self.prepare.private_file(self.root, "runtime.json", "forbidden", wrong_identity)
        self.root.chmod(0o777)
        try:
            with self.assertRaises(ValueError):
                self.prepare.private_file(self.root, "runtime.json", "forbidden", identity)
        finally:
            self.root.chmod(0o700)
        linked = self.root / "linked-root"
        linked.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.prepare.private_file(linked, "runtime.json", "forbidden", identity)
        self.assertEqual(destination.read_text(), "own inert runtime value")
