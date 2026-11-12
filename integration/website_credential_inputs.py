import os

from integration.website_transport_fixtures import WebsiteTransportCase


class ActualWebsiteCredentialInputCases(WebsiteTransportCase):
    def test_actual_file_growth_after_size_check_is_bounded_and_rejected_before_cache_or_transport(self):
        supplied = self.root / "own-growing-input"
        supplied.write_bytes(b"X" * 65536)
        supplied.chmod(0o600)
        _, error = self.transport(
            mode="growing-source",
            values={"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": supplied, "OWN_GROW_CREDENTIAL": supplied},
            success=False,
        )
        self.assertIn("begrenzte reguläre Datei", error)
        self.assertEqual(supplied.stat().st_size, 65537)
        self.assertFalse((self.workspace / ".local").exists())
        self.assertEqual(list(self.capture.iterdir()), [])

    def test_actual_credential_byte_limits_accept_65535_and_65536_but_reject_65537_for_direct_and_file_input(self):
        supplied = self.root / "own-credential-input"
        for variable, cached in [("WEBSITES_SSH_KEY", "identity"), ("WEBSITES_SSH_HOST_KEYS", "known_hosts")]:
            for mode in ["direct", "file"]:
                for size in [65535, 65536, 65537]:
                    with self.subTest(variable=variable, mode=mode, size=size):
                        value = "X" * size
                        values = {variable: value}
                        if mode == "file":
                            supplied.write_text(value)
                            supplied.chmod(0o600)
                            values = {variable: None, variable + "_FILE": supplied}
                        directory = self.workspace / ".local/ssh"
                        before = {path.name: path.read_bytes() for path in directory.iterdir()} if directory.exists() else {}
                        self.transport(values=values, success=size <= 65536)
                        if size <= 65536:
                            self.assertEqual((directory / cached).read_bytes(), value.encode() + b"\n")
                        else:
                            self.assertEqual({path.name: path.read_bytes() for path in directory.iterdir()}, before)
                        self.assertEqual(list(self.capture.iterdir()), [])

    def test_actual_credential_sources_reject_missing_ambiguous_linked_nonregular_open_or_invalid_utf8_before_cache_mutation(self):
        supplied = self.root / "own-input"
        supplied.write_text("OWN-INERT-PRIVATE-CREDENTIAL")
        supplied.chmod(0o600)
        linked = self.root / "own-linked-input"
        linked.symlink_to(supplied)
        fifo = self.root / "own-input-fifo"
        os.mkfifo(fifo)
        invalid = self.root / "own-invalid-utf8"
        invalid.write_bytes(b"\xff")
        invalid.chmod(0o600)
        opened = self.root / "own-public-mode-input"
        opened.write_text("OWN-INERT-PRIVATE-CREDENTIAL")
        opened.chmod(0o644)
        cases = [
            {"WEBSITES_SSH_KEY": None},
            {"WEBSITES_SSH_KEY": ""},
            {"WEBSITES_SSH_KEY": " \n\t"},
            {"WEBSITES_SSH_HOST_KEYS": None},
            {"WEBSITES_SSH_HOST_KEYS": ""},
            {"WEBSITES_SSH_HOST_KEYS": "\n"},
            {"WEBSITES_SSH_KEY_FILE": supplied},
            {"WEBSITES_SSH_HOST_KEYS_FILE": supplied},
            {"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": self.root / "absent"},
            {"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": linked},
            {"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": fifo},
            {"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": self.root},
            {"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": opened},
            {"WEBSITES_SSH_KEY": None, "WEBSITES_SSH_KEY_FILE": invalid},
        ]
        for index, values in enumerate(cases):
            with self.subTest(invalid_source=index):
                self.transport(values=values, success=False)
                self.assertFalse((self.workspace / ".local").exists())
                self.assertEqual(list(self.capture.iterdir()), [])
                self.assertEqual(supplied.read_text(), "OWN-INERT-PRIVATE-CREDENTIAL")

    def test_actual_direct_input_limit_counts_utf8_bytes_and_public_hosts_file_is_read_only(self):
        supplied = self.root / "own-public-hosts-input"
        supplied.write_bytes(b"OWN-INERT-PUBLIC-HOSTS\n\n")
        supplied.chmod(0o644)
        for count in [32767, 32768, 32769]:
            with self.subTest(utf8_characters=count):
                self.transport(
                    values={"WEBSITES_SSH_KEY": "ä" * count, "WEBSITES_SSH_HOST_KEYS": None, "WEBSITES_SSH_HOST_KEYS_FILE": supplied},
                    success=count <= 32768,
                )
                self.assertEqual(supplied.read_bytes(), b"OWN-INERT-PUBLIC-HOSTS\n\n")
                self.assertEqual(supplied.stat().st_mode & 0o777, 0o644)
                if count <= 32768:
                    self.assertEqual((self.workspace / ".local/ssh/known_hosts").read_bytes(), b"OWN-INERT-PUBLIC-HOSTS\n")
        self.assertEqual(list(self.capture.iterdir()), [])
