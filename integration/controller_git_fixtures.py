import json
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.controller_test_source import controller_module


class ControllerGitProcessCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-git-")))
        self.controller = controller_module("domain_controller")
        self.repository = controller_module("domain_repository")
        self.error = controller_module("domain_registry").DomainConfigurationError
        self.state, self.status, self.routing, self.seed, self.remote = [
            self.root / name for name in ["state", "status", "routing", "seed", "remote.git"]
        ]
        for directory in [self.state, self.status, self.routing, self.seed]:
            directory.mkdir(mode=0o700)
        self.native_run = subprocess.run
        self.environment = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(self.root),
            "LANG": "C.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_AUTHOR_NAME": "Own isolated controller",
            "GIT_AUTHOR_EMAIL": "own@example.invalid",
            "GIT_COMMITTER_NAME": "Own isolated controller",
            "GIT_COMMITTER_EMAIL": "own@example.invalid",
        }
        self.git(self.root, "init", "--bare", "--initial-branch=main", str(self.remote))
        self.git(self.seed, "init", "--initial-branch=main")
        self.git(self.seed, "remote", "add", "origin", str(self.remote))
        self.entry = self.seed / "customer-domains" / ("a" * 64 + ".json")
        self.entry.parent.mkdir()
        (self.seed / "keep.txt").write_text("Own unrelated Git fixture")
        self.record = {"version": 1, "generation": 1, "hostname": "own-controller.example.org", "enabled": False}
        self.before = self.commit_record()
        self.fetches = []

        def transport(command, **options):
            if command[0] == "git" and "fetch" in command:
                self.assertEqual(command[-2:], [self.repository.repository_url, "+refs/heads/main:refs/remotes/domain/main"])
                environment = options["env"]
                settings = {environment[f"GIT_CONFIG_KEY_{index}"]: environment[f"GIT_CONFIG_VALUE_{index}"] for index in range(7)}
                self.assertEqual(
                    (environment["GIT_TERMINAL_PROMPT"], settings["protocol.allow"], settings["http.followRedirects"]), ("0", "never", "false")
                )
                self.assertEqual(settings["core.hooksPath"], "/dev/null")
                self.fetches.append(list(command))
                command = [command[0], "-c", "protocol.file.allow=always", *command[1:-2], str(self.remote), command[-1]]
            return self.native_run(command, **options)

        self.enterContext(patch.object(self.repository.subprocess, "run", side_effect=transport))
        self.enterContext(patch.dict(os.environ, {"DOMAIN_ROUTING_DIRECTORY": str(self.routing), "HOSTING_SERVER_ID": "server1"}))
        self.credentials = self.root / "inert-credentials.json"
        self.credentials.write_text(json.dumps({"username": "own-user", "token": "own_test_only_" + "a" * 24}))
        self.credentials.chmod(0o600)

    def git(self, directory, *arguments):
        result = self.native_run(
            ["git", "-c", "core.hooksPath=/dev/null", "-C", str(directory), *arguments],
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        return result.stdout.strip()

    def commit_record(self):
        self.entry.write_text(json.dumps(self.record))
        self.entry.chmod(0o644)
        return self.commit_current_files()

    def commit_current_files(self):
        self.git(self.seed, "add", "--all")
        self.git(self.seed, "commit", "--quiet", "-m", "Own controller test record")
        self.git(self.seed, "push", "--quiet", "--force", "origin", "HEAD:main")
        return self.git(self.seed, "rev-parse", "HEAD")

    def synchronize(self):
        return self.controller.synchronize(self.state, self.status, self.credentials)

    def marker(self):
        return (self.state / "last-commit").read_text().strip()
