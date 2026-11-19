import hashlib
import os
import stat
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from app.agent_files import AgentFileError
from app.test_cases.workspace_fixtures import WorkspaceCase, mebibyte
from app.website_limits import maximum_website_files


class WorkspaceFileCases(WorkspaceCase):
    def test_workspace_snapshot_is_sorted_utf8_and_binds_binary_bytes_without_mutation(self):
        self.write("z.txt", "Eigene Grüße".encode())
        self.write("media/own.png", b"own-opaque-binary-fixture")
        files = self.workspace.files()
        snapshot = self.workspace.snapshot()
        self.assertEqual([entry["path"] for entry in snapshot], sorted(files))
        self.assertEqual({entry["path"]: entry.get("content") for entry in snapshot if "content" in entry}["z.txt"], "Eigene Grüße")
        media = next(entry for entry in snapshot if entry["path"].endswith(".png"))
        self.assertEqual(media, {"path": "media/own.png", "sha256": hashlib.sha256(files["media/own.png"]).hexdigest(), "bytes": 25})
        fingerprint = self.workspace.fingerprint()
        self.assertEqual(self.workspace.files(), files)
        self.assertEqual(self.workspace.fingerprint(), fingerprint)
        self.write("z.txt", b"Own changed")
        self.assertNotEqual(self.workspace.fingerprint(), fingerprint)

    def test_workspace_rejects_linked_files_directories_and_fifo_without_following_foreign_content(self):
        foreign = self.directory / "foreign"
        foreign.mkdir()
        sentinel = foreign / "own.txt"
        sentinel.write_bytes(b"Own foreign sentinel")
        for directory in [False, True]:
            target = self.workspace.site / "linked.txt"
            target.symlink_to(foreign if directory else sentinel)
            with self.subTest(directory=directory), self.assertRaises(AgentFileError):
                self.workspace.files()
            target.unlink()
        fifo = self.workspace.site / "own.txt"
        os.mkfifo(fifo)
        with self.assertRaises(AgentFileError):
            self.workspace.files()
        self.assertEqual(sentinel.read_bytes(), b"Own foreign sentinel")

    def test_workspace_file_count_and_individual_binary_size_have_exact_limits(self):
        for index in range(maximum_website_files):
            self.write(f"own-{index:03}.txt", b"x")
        with self.assertRaises(AgentFileError):
            self.workspace.files()
        (self.workspace.site / f"own-{maximum_website_files - 1:03}.txt").unlink()
        self.assertEqual(len(self.workspace.files()), maximum_website_files)
        (self.workspace.site / f"own-{maximum_website_files - 2:03}.txt").unlink()
        self.assertEqual(len(self.workspace.files()), maximum_website_files - 1)
        for path in self.workspace.site.glob("own-*.txt"):
            path.unlink()
        for difference in [-1, 0, 1]:
            content = b"x" * (20 * mebibyte + difference)
            self.write("own.mp4", content)
            with self.subTest(bytes=len(content)):
                if difference > 0:
                    with self.assertRaises(AgentFileError):
                        self.workspace.files()
                else:
                    self.assertEqual(self.workspace.files()["own.mp4"], content)

    @patch("app.agent_workspace.maximum_website_bytes", 50 * mebibyte)
    def test_workspace_aggregate_bytes_are_bounded_including_text_and_media(self):
        initial = len(self.workspace.files()["index.html"])
        self.write("first.mp4", b"x" * (20 * mebibyte))
        self.write("second.mp4", b"y" * (20 * mebibyte))
        for difference in [-1, 0, 1]:
            self.write("last.mp4", b"z" * (10 * mebibyte - initial + difference))
            with self.subTest(bytes=50 * mebibyte + difference):
                if difference > 0:
                    with self.assertRaises(AgentFileError):
                        self.workspace.files()
                else:
                    self.assertEqual(sum(map(len, self.workspace.files().values())), 50 * mebibyte + difference)

    def test_workspace_streams_binary_snapshots_and_never_loads_media_for_text_reads_or_replacements(self):
        content = b"Own original PDF bytes"
        self.write("assets/original.pdf", content)
        original_read = Path.read_bytes

        def text_read(path):
            self.assertNotEqual(path.suffix, ".pdf")
            return original_read(path)

        with patch.object(Path, "read_bytes", text_read):
            snapshot = self.workspace.snapshot()
            self.assertEqual(self.workspace.files(text_only=True), {"index.html": b"Own index"})
            self.workspace.apply(self.change({"index.html": "Own changed index"}))
            self.workspace.receive_media({"assets/next.pdf": b"Own next PDF"})
        record = next(entry for entry in snapshot if entry["path"].endswith(".pdf"))
        self.assertEqual(record, {"path": "assets/original.pdf", "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)})
        self.assertEqual((self.workspace.site / "assets/original.pdf").read_bytes(), content)
        previous = self.workspace.fingerprint()
        self.write("assets/original.pdf", b"Changed original PDF bytes")
        self.assertNotEqual(self.workspace.fingerprint(), previous)

    def test_workspace_invalid_text_snapshot_is_rejected_without_rewriting_source(self):
        for content in [b"\xff", b"own\x00text", b"x" * 151]:
            self.write("own.txt", content)
            before = self.workspace.files()
            with self.subTest(content=content), self.assertRaises(AgentFileError):
                self.workspace.snapshot()
            self.assertEqual(self.workspace.files(), before)

    def test_workspace_apply_preserves_unmentioned_content_and_returns_private_verified_snapshot(self):
        self.write("obsolete.txt", b"Own obsolete")
        self.write("media/keep.png", b"Own retained media")
        response = self.change({"index.html": "Own new index", "nested/style.css": "body { color: blue; }"}, ["obsolete.txt"])
        original = deepcopy(response)
        snapshot = self.workspace.apply(response)
        self.assertEqual(response, original)
        self.assertEqual(
            self.workspace.files(),
            {"index.html": b"Own new index", "media/keep.png": b"Own retained media", "nested/style.css": b"body { color: blue; }"},
        )
        self.assertEqual(snapshot, self.workspace.snapshot())
        self.assertFalse((self.workspace.site / "obsolete.txt").exists())
        for name in ["index.html", "nested/style.css"]:
            self.assertEqual(stat.S_IMODE((self.workspace.site / name).stat().st_mode), 0o600)
