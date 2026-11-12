import os
import stat

from integration.website_transport_fixtures import WebsiteTransportCase


class ActualWebsiteCredentialCases(WebsiteTransportCase):
    def test_actual_connection_validates_target_and_port_boundaries_before_creating_credentials_or_starting_transport(self):
        invalid = {
            "WEBSITES_SSH_HOST": ["", "-host", "own host", "host;id", "host\n", "user@host", "https://host"],
            "WEBSITES_SSH_USER": ["", "-user", "Root", "own user", "own;id", "user\n"],
            "WEBSITES_SSH_PORT": ["", "0", "65536", "-1", "22;id", "2.5"],
            "WEBSITES_STORAGE": ["relative", "/", "/srv/../other", "/srv/space path", "/srv/own;id", "/srv/path/"],
        }
        for name, values in invalid.items():
            for value in values:
                with self.subTest(parameter=name, value=value):
                    self.transport(values={name: value}, success=False)
                    self.assertFalse((self.workspace / ".local").exists())
                    self.assertEqual(list(self.capture.iterdir()), [])

    def test_actual_connection_normal_and_file_credentials_are_private_replayable_and_keep_strict_ssh_options(self):
        supplied = self.root / "own-key-input"
        supplied.write_text("OWN-INERT-NOT-A-PRIVATE-KEY\n\n")
        supplied.chmod(0o600)
        for port in ["1", "22", "65535"]:
            for mode in ["direct", "file"]:
                with self.subTest(port=port, mode=mode):
                    directory = self.workspace / ".local/ssh"
                    if directory.exists():
                        directory.chmod(0o755)
                        for path in directory.iterdir():
                            path.chmod(0o644)
                    values = {"WEBSITES_SSH_PORT": port}
                    if mode == "file":
                        values.update(WEBSITES_SSH_KEY=None, WEBSITES_SSH_KEY_FILE=supplied)
                    options, destination, actual_port, storage = self.connection(values)
                    self.assertEqual(
                        (destination, actual_port, storage), ("own_publisher@own.example.invalid", port, "/srv/website-project/websites")
                    )
                    for option in ["StrictHostKeyChecking=yes", "BatchMode=yes", "IdentitiesOnly=yes", "ConnectTimeout=20"]:
                        self.assertIn(option, options)
                    directory = self.workspace / ".local/ssh"
                    self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
                    self.assertEqual(sorted(path.name for path in directory.iterdir()), ["identity", "known_hosts"])
                    for name in ["identity", "known_hosts"]:
                        self.assertEqual(stat.S_IMODE((directory / name).stat().st_mode), 0o600)
                    self.assertEqual((directory / "identity").read_text(), "OWN-INERT-NOT-A-PRIVATE-KEY\n")
                    self.assertEqual((directory / "known_hosts").read_text(), "OWN-INERT-NOT-A-HOST-KEY\n")
                    self.assertEqual(list(self.capture.iterdir()), [])

    def test_actual_credential_targets_reject_directory_file_symlink_and_hardlink_without_touching_other_bytes(self):
        sentinel = self.root / "own-sentinel"
        sentinel.write_bytes(b"Own protected original bytes")
        kinds = ["local-directory", "ssh-directory", "identity-link", "hosts-link", "identity-hardlink", "identity-directory", "hosts-fifo"]
        for index, kind in enumerate(kinds):
            with self.subTest(target=kind):
                workspace = self.root / ("own-work-" + str(index))
                workspace.mkdir()
                outside = self.root / ("own-outside-" + str(index))
                outside.mkdir()
                directory = workspace / ".local/ssh"
                if kind == "local-directory":
                    (workspace / ".local").symlink_to(outside, target_is_directory=True)
                elif kind == "ssh-directory":
                    directory.parent.mkdir()
                    directory.symlink_to(outside, target_is_directory=True)
                else:
                    directory.mkdir(parents=True)
                    target = directory / ("known_hosts" if kind.startswith("hosts-") else "identity")
                    if kind.endswith("hardlink"):
                        target.hardlink_to(sentinel)
                    elif kind.endswith("directory"):
                        target.mkdir()
                    elif kind.endswith("fifo"):
                        os.mkfifo(target)
                    else:
                        target.symlink_to(sentinel)
                self.transport(workspace=workspace, success=False)
                self.assertEqual(sentinel.read_bytes(), b"Own protected original bytes")
                self.assertEqual(list(outside.iterdir()), [])
                if directory.is_dir() and not directory.is_symlink():
                    self.assertEqual(list(directory.glob(".credential-*")), [])
                self.assertEqual(list(self.capture.iterdir()), [])

    def test_actual_failed_atomic_credential_replacement_retains_previous_file_and_removes_only_own_temporary_output(self):
        self.connection()
        directory = self.workspace / ".local/ssh"
        previous = {path.name: path.read_bytes() for path in directory.iterdir()}
        _, error = self.transport(mode="replace-failure", success=False)
        self.assertIn("Own controlled credential replacement failed", error)
        self.assertEqual({path.name: path.read_bytes() for path in directory.iterdir()}, previous)
        self.assertEqual(list(self.capture.iterdir()), [])
