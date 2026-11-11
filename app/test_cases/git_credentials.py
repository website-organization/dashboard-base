import os
import shlex
import sys
from copy import deepcopy
from unittest.mock import patch

from app.git_authentication import https_git_environment
from app.git_credential_helper import credential_response
from app.test_cases.credential_fixtures import CredentialCase


class GitCredentialCases(CredentialCase):
    def setUp(self):
        super().setUp()
        self.credentials = {"username": "own-test-runner", "token": "own_" + ("a" * 20)}
        self.save(self.credentials)
        self.repository = "website-organization/bievjucs-websites.git"
        self.request = "protocol=https\nhost=github.com\npath=" + self.repository + "\n"

    def test_git_credentials_are_released_only_for_exact_repository_host_protocol_and_user(self):
        expected = "username=" + self.credentials["username"] + "\npassword=" + self.credentials["token"] + "\n\n"
        self.assertEqual(credential_response(self.path, "get", self.request), expected)
        for request in [
            self.request.replace("https", "http"),
            self.request.replace("github.com", "foreign.invalid"),
            self.request.replace(self.repository, "website-organization/foreign.git"),
            self.request + "username=foreign\n",
            self.request + "host=github.com\n",
            self.request + "broken\n",
        ]:
            with self.subTest(request=request):
                self.assertEqual(credential_response(self.path, "get", request), "")
        for operation in ["store", "erase", "unknown"]:
            self.assertEqual(credential_response(self.directory / "absent", operation, self.request), "")
        self.assertEqual(credential_response(self.path, "get", self.request + "capability[]=own\nwwwauth[]=own\n"), expected)
        other = "website-organization/bievjucs-websites-devops.git"
        self.assertEqual(credential_response(self.path, "get", self.request.replace(self.repository, other), other), expected)
        with self.assertRaises(ValueError):
            credential_response(self.path, "get", self.request, "foreign/repository.git")

    def test_git_credentials_require_owned_private_regular_file_without_links_or_oversized_content(self):
        for mode in [0o640, 0o644, 0o660]:
            self.path.chmod(mode)
            with self.subTest(mode=oct(mode)), self.assertRaises(ValueError):
                credential_response(self.path, "get", self.request)
        self.path.chmod(0o600)
        with patch("app.git_credential_helper.os.geteuid", return_value=self.path.stat().st_uid + 1), self.assertRaises(ValueError):
            credential_response(self.path, "get", self.request)
        link = self.directory / "linked.json"
        link.symlink_to(self.path)
        fifo = self.directory / "own-fifo"
        os.mkfifo(fifo, 0o600)
        for path in [link, fifo, self.directory]:
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                credential_response(path, "get", self.request)
        content = self.path.read_bytes()
        for size in [4095, 4096, 4097]:
            self.path.write_bytes(content + b" " * (size - len(content)))
            with self.subTest(bytes=size):
                if size > 4096:
                    with self.assertRaises(ValueError):
                        credential_response(self.path, "get", self.request)
                else:
                    self.assertTrue(credential_response(self.path, "get", self.request).startswith("username=own-test-runner\n"))

    def test_git_credential_username_token_shapes_and_exact_length_boundaries(self):
        for field, values in {
            "username": [("x", True), ("x" * 100, True), ("x" * 101, False), ("", False), ("bad\nuser", False), ([], False)],
            "token": [("x" * 19, False), ("x" * 20, True), ("x" * 300, True), ("x" * 301, False), ("bad-token-value" * 2, False), (None, False)],
        }.items():
            for value, accepted in values:
                self.save({**self.credentials, field: value})
                with self.subTest(field=field, length=len(value) if isinstance(value, str) else None):
                    if accepted:
                        self.assertIn("password=", credential_response(self.path, "get", self.request))
                    else:
                        with self.assertRaises(ValueError):
                            credential_response(self.path, "get", self.request)

    def test_git_environment_quotes_credential_paths_and_disables_redirects_without_mutating_caller(self):
        environment = {"OWN": "own", "GIT_CONFIG_COUNT": "99"}
        original = deepcopy(environment)
        filename = self.directory / "own spaced credentials.json"
        for name in ["bievjucs-websites", "bievjucs-websites-devops"]:
            repository = "https://github.com/website-organization/" + name + ".git"
            result = https_git_environment(environment, repository, filename)
            self.assertEqual(result["GIT_CONFIG_COUNT"], "4")
            self.assertEqual((result["GIT_CONFIG_KEY_3"], result["GIT_CONFIG_VALUE_3"]), ("http.followRedirects", "false"))
            arguments = shlex.split(result["GIT_CONFIG_VALUE_1"][1:])
            self.assertEqual((arguments[0], arguments[2], arguments[3]), (sys.executable, str(filename), "website-organization/" + name + ".git"))
        self.assertEqual(environment, original)
        for repository in ["http://github.com/website-organization/bievjucs-websites.git", "https://foreign.invalid/own.git"]:
            with self.subTest(repository=repository), self.assertRaises(ValueError):
                https_git_environment(environment, repository, filename)
