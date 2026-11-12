import hashlib
import io
import json
import shlex
import tarfile

from integration.website_transport_fixtures import WebsiteTransportCase


class ActualWebsiteRemoteReleaseCases(WebsiteTransportCase):
    def test_actual_remote_actions_build_only_owned_archive_and_exact_strict_ssh_argv_without_starting_network(self):
        artifact = self.artifact()
        (self.workspace / "dist/own-unrelated-site").mkdir()
        (self.workspace / "dist/own-unrelated-site/index.html").write_bytes(b"Own unrelated never included")
        before = {path.name: path.read_bytes() for path in artifact.iterdir()}
        for action, arguments, program, parameters in [
            ("publish", ["a" * 40, "7"], "publish.py", ["own-site", "a" * 40, "/srv/own-websites", "7"]),
            ("delete", ["DELETE:own-site"], "delete_published.py", ["own-site", "/srv/own-websites", "DELETE:own-site"]),
            (
                "purge",
                ["a" * 40, "7", "PURGE:own-site:7:" + "a" * 40],
                "purge_demo.py",
                ["own-site", "a" * 40, "7", "/srv/own-websites", "PURGE:own-site:7:" + "a" * 40],
            ),
        ]:
            with self.subTest(action=action):
                self.transport([action, "own-site", *arguments], mode="release", values={"WEBSITES_STORAGE": "/srv/own-websites"})
                actual = json.loads((self.capture / "arguments.json").read_text())
                self.assertEqual(
                    actual[:-1],
                    [
                        "-i",
                        ".local/ssh/identity",
                        "-o",
                        "UserKnownHostsFile=.local/ssh/known_hosts",
                        "-o",
                        "StrictHostKeyChecking=yes",
                        "-o",
                        "BatchMode=yes",
                        "-o",
                        "ConnectTimeout=20",
                        "-o",
                        "IdentitiesOnly=yes",
                        "-p",
                        "22",
                        "own_publisher@own.example.invalid",
                    ],
                )
                self.assertTrue(actual[-1].startswith("set -eu; umask 022; trap "))
                self.assertIn("/srv/own-websites/.incoming/own-site-", actual[-1])
                self.assertTrue(actual[-1].endswith(shlex.join(["python3", "scripts/" + program, *parameters])))
                with tarfile.open(fileobj=io.BytesIO((self.capture / "payload.tgz").read_bytes()), mode="r:gz") as archive:
                    names = archive.getnames()
                    scripts = ["storage.py", "publish.py", "delete_published.py", "purge_demo.py"]
                    for name in scripts:
                        content = archive.extractfile("scripts/" + name).read()
                        self.assertEqual(hashlib.sha256(content).hexdigest(), self.manifest["files"]["scripts/" + name])
                    self.assertTrue(all(name in ["scripts/" + script for script in scripts] or name.startswith("dist/own-site") for name in names))
                    self.assertEqual(len(names), 7 if action == "publish" else 4)
                    if action == "publish":
                        self.assertEqual(archive.extractfile("dist/own-site/index.html").read(), before["index.html"])
                        self.assertEqual(archive.extractfile("dist/own-site/.website-release.json").read(), before[".website-release.json"])
                self.assertEqual({path.name: path.read_bytes() for path in artifact.iterdir()}, before)

    def test_actual_invalid_remote_action_slug_arguments_version_confirmation_or_artifact_never_creates_credentials_or_transport(self):
        cases = [
            [],
            ["publish"],
            ["unknown", "own-site"],
            ["publish", "../foreign", "a" * 40, "7"],
            ["publish", "own-site"],
            ["publish", "own-site", "A" * 40, "7"],
            ["publish", "own-site", "a" * 39, "7"],
            ["publish", "own-site", "a" * 40, "-1"],
            ["publish", "own-site", "a" * 40, "1000000000000"],
            ["publish", "own-site", "a" * 40, "7"],
            ["delete", "own-site", "DELETE:other"],
            ["delete", "own-site", "DELETE:own-site", "extra"],
            ["purge", "own-site", "a" * 40, "7", "PURGE:other:7:" + "a" * 40],
            ["purge", "own-site", "a" * 40, "7", "PURGE:own-site:8:" + "a" * 40],
            ["purge", "own-site", "a" * 40, "7", "PURGE:own-site:7:" + "b" * 40],
            ["purge", "own-site", "a" * 40, "-1", "PURGE:own-site:-1:" + "a" * 40],
        ]
        for index, arguments in enumerate(cases):
            with self.subTest(invalid_action=index):
                self.transport(arguments, mode="release", success=False)
                self.assertFalse((self.workspace / ".local").exists())
                self.assertEqual(list(self.capture.iterdir()), [])
        artifact = self.artifact()
        (artifact / "index.html").unlink()
        with self.subTest(missing_entry=True):
            self.transport(["publish", "own-site", "a" * 40, "7"], mode="release", success=False)
            self.assertFalse((self.workspace / ".local").exists())
            self.assertEqual(list(self.capture.iterdir()), [])

    def test_actual_transport_nonzero_exit_propagates_and_never_modifies_local_artifact_or_foreign_storage(self):
        artifact = self.artifact()
        before = self.storage_rules.digest_tree(artifact)
        _, error = self.transport(["publish", "own-site", "a" * 40, "7"], mode="release", values={"OWN_TRANSPORT_STATUS": "42"}, success=False)
        self.assertIn("exit status 42", error)
        self.assertTrue((self.capture / "payload.tgz").is_file())
        self.assertEqual(self.storage_rules.digest_tree(artifact), before)
        self.assertEqual(list(self.store.glob("own-site*")), [])
