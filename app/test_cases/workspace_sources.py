import os
import stat
from contextlib import nullcontext
from itertools import product
from unittest.mock import patch

from app.agent_files import AgentFileError
from app.agent_workspace import agent_workspace
from app.test_cases.workspace_fixtures import WorkspaceCase, mebibyte
from app.website_limits import maximum_website_files


class WorkspaceSourceCases(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.parent = self.directory / "temporary"
        self.parent.mkdir(mode=0o700)
        self.source = self.directory / "source" / "own-site"
        self.source.mkdir(parents=True)
        (self.source / "index.html").write_text("Own original")

    def test_workspace_source_copy_is_private_isolated_and_cleaned_after_success_or_exception(self):
        for mode, failure in product([0o700, 0o2700], [False, True]):
            self.parent.chmod(mode)
            with self.subTest(parent_mode=oct(mode), failure=failure):
                expected = self.assertRaisesRegex(RuntimeError, "Own controlled caller failure") if failure else nullcontext()
                with expected, agent_workspace("own-site", self.source, directory=self.parent) as workspace:
                    location = workspace.root
                    self.assertEqual(workspace.files(), {"index.html": b"Own original"})
                    self.assertIn(stat.S_IMODE(location.stat().st_mode), {0o700, 0o2700})
                    self.assertEqual(location.stat().st_gid, self.parent.stat().st_gid)
                    self.assertEqual(stat.S_IMODE((workspace.site / "index.html").stat().st_mode), 0o600)
                    workspace.apply(self.change({"index.html": "Own changed"}))
                    self.assertEqual(workspace.files(), {"index.html": b"Own changed"})
                    if failure:
                        raise RuntimeError("Own controlled caller failure")
                self.assertFalse(location.exists())
                self.assertEqual(list(self.parent.iterdir()), [])
                self.assertEqual((self.source / "index.html").read_bytes(), b"Own original")

    def test_workspace_foreign_missing_or_linked_source_is_rejected_and_temporary_root_removed(self):
        wrong = self.directory / "other-site"
        wrong.mkdir()
        linked = self.directory / "link" / "own-site"
        linked.parent.mkdir()
        linked.symlink_to(self.source)
        for source in [wrong, linked, self.directory / "absent" / "own-site"]:
            with self.subTest(source=source), self.assertRaises(AgentFileError), agent_workspace("own-site", source, directory=self.parent):
                self.fail("Invalid source yielded a workspace")
            self.assertEqual(list(self.parent.iterdir()), [])

    def test_workspace_copy_rejects_links_fifo_and_invalid_text_before_yield(self):
        entry = self.source / "own.txt"
        for kind in ["link", "fifo", "utf8", "long"]:
            if kind == "link":
                entry.symlink_to(self.directory / "foreign.txt")
            elif kind == "fifo":
                os.mkfifo(entry)
            else:
                entry.write_bytes(b"\xff" if kind == "utf8" else b"x" * 151)
            with self.subTest(kind=kind), self.assertRaises(AgentFileError), agent_workspace("own-site", self.source, directory=self.parent):
                self.fail("Invalid file yielded a workspace")
            entry.unlink()
            self.assertEqual(list(self.parent.iterdir()), [])

    def test_workspace_copy_enforces_file_count_and_individual_media_size(self):
        for index in range(maximum_website_files):
            (self.source / f"own-{index:03}.txt").write_bytes(b"Own")
        with self.assertRaises(AgentFileError), agent_workspace("own-site", self.source, directory=self.parent):
            self.fail("Oversized source yielded a workspace")
        (self.source / f"own-{maximum_website_files - 1:03}.txt").unlink()
        with agent_workspace("own-site", self.source, directory=self.parent) as workspace:
            self.assertEqual(len(workspace.files()), maximum_website_files)
        (self.source / f"own-{maximum_website_files - 2:03}.txt").unlink()
        with agent_workspace("own-site", self.source, directory=self.parent) as workspace:
            self.assertEqual(len(workspace.files()), maximum_website_files - 1)
        for path in self.source.glob("own-*.txt"):
            path.unlink()
        for difference in [-1, 0, 1]:
            (self.source / "large.mp4").write_bytes(b"x" * (20 * mebibyte + difference))
            with self.subTest(bytes=20 * mebibyte + difference):
                if difference > 0:
                    with self.assertRaises(AgentFileError), agent_workspace("own-site", self.source, directory=self.parent):
                        self.fail("Oversized media yielded a workspace")
                else:
                    with agent_workspace("own-site", self.source, directory=self.parent) as workspace:
                        self.assertEqual(len(workspace.files()["large.mp4"]), 20 * mebibyte + difference)
        self.assertEqual(list(self.parent.iterdir()), [])

    @patch("app.agent_workspace.maximum_website_bytes", 50 * mebibyte)
    def test_workspace_source_aggregate_limit_is_checked_before_yield_and_always_cleans_partial_copy(self):
        initial = len((self.source / "index.html").read_bytes())
        (self.source / "first.mp4").write_bytes(b"x" * (20 * mebibyte))
        (self.source / "second.mp4").write_bytes(b"y" * (20 * mebibyte))
        for difference in [-1, 0, 1]:
            (self.source / "last.mp4").write_bytes(b"z" * (10 * mebibyte - initial + difference))
            with self.subTest(bytes=50 * mebibyte + difference):
                if difference > 0:
                    with self.assertRaises(AgentFileError), agent_workspace("own-site", self.source, directory=self.parent):
                        self.fail("Oversized source yielded a workspace")
                else:
                    with agent_workspace("own-site", self.source, directory=self.parent) as workspace:
                        self.assertEqual(sum(map(len, workspace.files().values())), 50 * mebibyte + difference)
            self.assertEqual(list(self.parent.iterdir()), [])
