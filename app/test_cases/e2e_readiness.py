import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from flask import Flask

from app.e2e_readiness import readable_runtime_file, runtime_git_ready, website_runtime_unavailable, writable_runner_directory
from app.test_cases.runtime_configuration import configure_own_runtime_files


class E2EReadinessCases(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory(prefix="own-e2e-readiness-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.application = Flask(__name__)
        configure_own_runtime_files(self.application, self.directory)
        self.context = self.application.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)

    def test_ready_configuration_is_readonly_and_does_not_create_runner_directory_or_invoke_provider(self):
        before = {path.name: (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mode) for path in self.directory.iterdir()}
        with (
            patch.object(Path, "mkdir", side_effect=AssertionError("Readiness must not create directories")),
            patch.object(Path, "chmod", side_effect=AssertionError("Readiness must not change modes")),
            patch("subprocess.Popen", side_effect=AssertionError("Readiness must not run processes")),
        ):
            self.assertIsNone(website_runtime_unavailable())
            self.assertIsNone(website_runtime_unavailable())
        self.assertFalse((self.directory / "uncreated-private-runner").exists())
        after = {path.name: (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mode) for path in self.directory.iterdir()}
        self.assertEqual(before, after)

    def test_missing_runtime_prerequisites_report_specific_safe_reason_without_secret_values(self):
        original = dict(self.application.config)
        for key, value, reason in [
            ("GMAIL_CREDENTIALS_FILE", None, "Gmail"),
            ("WEBSITE_RUNNER_DIRECTORY", None, "Arbeitsbereich"),
            ("CODEX_BINARY", None, "Codex-CLI"),
            ("CODEX_BINARY", "own-nonexistent-cli-4736", "Codex-CLI"),
            ("CODEX_HOME", str(self.directory / "missing-auth"), "Anmeldekonfiguration"),
            ("CODEX_HOME", ["wrong-type"], "Anmeldekonfiguration"),
            ("WEBSITE_GIT_CREDENTIAL_FILE", None, "Git-Zugang"),
            ("WEBSITE_PUBLISH_KEY_FILE", str(self.directory / "missing-key"), "Vorschau-Publisher"),
        ]:
            with self.subTest(key=key, value=value):
                self.application.config.update(original)
                self.application.config[key] = value
                result = website_runtime_unavailable()
                self.assertIn(reason, result)
                self.assertNotIn("own-secret", result)
                self.assertNotIn("own-refresh", result)
                self.assertFalse((self.directory / "uncreated-private-runner").exists())
        self.application.config.update(original)
        authentication = self.directory / "readonly-authentication"
        authentication.mkdir(mode=0o700)
        (authentication / "auth.json").write_bytes((self.directory / "auth.json").read_bytes())
        (authentication / "auth.json").chmod(0o600)
        authentication.chmod(0o500)
        try:
            with self.subTest(readonly_authentication=True):
                self.application.config["CODEX_HOME"] = str(authentication)
                self.assertIn("Anmeldekonfiguration", website_runtime_unavailable())
        finally:
            authentication.chmod(0o700)

    def test_runtime_files_require_actual_readable_bounded_regular_file_and_private_owner_permissions(self):
        path = self.directory / "runtime-file"
        for size in [0, 1, 65535, 65536, 65537]:
            path.write_bytes(b"x" * size)
            path.chmod(0o600)
            with self.subTest(size=size):
                self.assertEqual(readable_runtime_file(path, private=True), 0 < size <= 65536)
        path.write_text("own")
        for mode in [0o600, 0o640, 0o644, 0o660, 0o700]:
            path.chmod(mode)
            with self.subTest(mode=oct(mode)):
                self.assertEqual(readable_runtime_file(path, private=True), mode in {0o600, 0o700})
        path.chmod(0o600)
        link = self.directory / "runtime-link"
        link.symlink_to(path)
        fifo = self.directory / "runtime-fifo"
        os.mkfifo(fifo)
        for value in [None, [], True, "", "\0", link, fifo, self.directory, self.directory / "missing"]:
            with self.subTest(invalid=value):
                self.assertFalse(readable_runtime_file(value, private=True))
        with patch("app.e2e_readiness.os.geteuid", return_value=os.geteuid() + 1):
            self.assertFalse(readable_runtime_file(path, private=True))

    def test_runner_directory_checks_existing_owner_and_creatable_parent_without_creating_paths(self):
        own = self.directory / "private"
        own.mkdir(mode=0o700)
        missing = own / "one" / "two"
        self.assertTrue(writable_runner_directory(missing))
        self.assertFalse(missing.exists())
        self.assertTrue(writable_runner_directory(own))
        link = self.directory / "directory-link"
        link.symlink_to(own, target_is_directory=True)
        dangling = self.directory / "dangling-link"
        dangling.symlink_to(self.directory / "missing-directory", target_is_directory=True)
        for value in [None, [], True, "", "\0", link, dangling, self.directory / "gmail.json"]:
            with self.subTest(invalid=value):
                self.assertFalse(writable_runner_directory(value))
        with patch("app.e2e_readiness.os.geteuid", return_value=os.geteuid() + 1):
            self.assertFalse(writable_runner_directory(own))

    def test_runtime_git_authentication_rejects_incomplete_conflicting_or_wrong_repository_without_emitting_token(self):
        original = dict(self.application.config)
        self.assertTrue(runtime_git_ready(original))
        for changes in [
            {"WEBSITE_GIT_KEY_FILE": str(self.directory / "auth.json")},
            {"WEBSITE_GIT_HOSTS_FILE": str(self.directory / "auth.json")},
            {"WEBSITE_REPOSITORY_URL": "https://github.com/foreign/repository.git"},
            {"WEBSITE_GIT_CREDENTIAL_FILE": str(self.directory / "missing-git")},
            {"WEBSITE_GIT_CREDENTIAL_FILE": str(self.directory / "auth.json")},
        ]:
            with self.subTest(changes=changes):
                self.assertFalse(runtime_git_ready({**original, **changes}))
        ssh = {
            **original,
            "WEBSITE_GIT_CREDENTIAL_FILE": None,
            "WEBSITE_REPOSITORY_URL": "git@github.com:website-organization/bievjucs-websites.git",
            "WEBSITE_GIT_KEY_FILE": str(self.directory / "auth.json"),
            "WEBSITE_GIT_HOSTS_FILE": str(self.directory / "git.json"),
        }
        self.assertTrue(runtime_git_ready(ssh))
        self.assertFalse(runtime_git_ready({**ssh, "WEBSITE_GIT_HOSTS_FILE": None}))
        self.application.config.update(WEBSITE_PUBLISH_KEY_FILE=ssh["WEBSITE_GIT_KEY_FILE"], WEBSITE_PUBLISH_HOSTS_FILE=ssh["WEBSITE_GIT_HOSTS_FILE"])
        self.assertIsNone(website_runtime_unavailable())
