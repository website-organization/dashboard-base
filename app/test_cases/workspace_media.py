import stat
from unittest.mock import patch

from app.agent_files import AgentFileError
from app.test_cases.workspace_fixtures import WorkspaceCase, mebibyte
from app.website_limits import maximum_website_files


class WorkspaceMediaCases(WorkspaceCase):
    def test_workspace_binary_media_replaces_only_declared_files_and_sets_private_permissions(self):
        self.write("keep.txt", b"Own retained")
        incoming = {"media/own.PNG": b"Own binary fixture", "sound/own.mp3": b"Own audio fixture"}
        before = dict(incoming)
        self.workspace.receive_media(incoming)
        self.assertEqual(incoming, before)
        self.assertEqual(self.workspace.files(), {"index.html": b"Own index", "keep.txt": b"Own retained", **incoming})
        for name in incoming:
            self.assertEqual(stat.S_IMODE((self.workspace.site / name).stat().st_mode), 0o600)
        self.workspace.receive_media({"media/own.PNG": b"Own replaced"})
        self.assertEqual(self.workspace.files()["sound/own.mp3"], b"Own audio fixture")

    def test_workspace_invalid_media_entry_rejects_entire_batch_before_writes(self):
        for invalid in [
            {"../own.png": b"Own"},
            {"own.txt": b"Own"},
            {"own.png": "not bytes"},
            {"own.png": bytearray(b"Own")},
            {"own.png": b""},
            {"own.png": b"x" * (20 * mebibyte + 1)},
        ]:
            before = self.workspace.files()
            with self.subTest(paths=list(invalid)), self.assertRaises(AgentFileError):
                self.workspace.receive_media({"first.png": b"Own would be written", **invalid})
            self.assertEqual(self.workspace.files(), before)

    def test_workspace_media_file_and_directory_conflicts_preserve_existing_bytes(self):
        self.write("parent.png", b"Own existing file")
        self.write("directory.png/child.css", b"Own child")
        for incoming in [{"parent.png/child.png": b"Own"}, {"directory.png": b"Own"}, {"new.png": b"Own", "new.png/child.png": b"Own"}]:
            before = self.workspace.files()
            with self.subTest(paths=list(incoming)), self.assertRaises(AgentFileError):
                self.workspace.receive_media(incoming)
            self.assertEqual(self.workspace.files(), before)

    @patch("app.agent_workspace.maximum_website_bytes", 50 * mebibyte)
    def test_workspace_media_count_and_total_bytes_include_existing_text(self):
        for index in range(maximum_website_files - 2):
            self.write(f"own-{index:03}.png", b"Own")
        self.workspace.receive_media({"last.png": b"Own"})
        self.assertEqual(len(self.workspace.files()), maximum_website_files)
        before = self.workspace.files()
        with self.assertRaises(AgentFileError):
            self.workspace.receive_media({"extra.png": b"Own"})
        self.assertEqual(self.workspace.files(), before)
        for path in self.workspace.site.glob("*.png"):
            path.unlink()
        self.workspace.receive_media({"first.mp4": b"x" * (20 * mebibyte), "second.mp4": b"y" * (20 * mebibyte)})
        initial = len(self.workspace.files()["index.html"])
        for difference in [-1, 0, 1]:
            content = b"z" * (10 * mebibyte - initial + difference)
            with self.subTest(bytes=50 * mebibyte + difference):
                if difference > 0:
                    before = self.workspace.files()
                    with self.assertRaises(AgentFileError):
                        self.workspace.receive_media({"last.mp4": content})
                    self.assertEqual(self.workspace.files(), before)
                else:
                    self.workspace.receive_media({"last.mp4": content})
                    self.assertEqual(sum(map(len, self.workspace.files().values())), 50 * mebibyte + difference)
