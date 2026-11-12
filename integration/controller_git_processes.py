import fcntl
import json
from pathlib import Path
from unittest.mock import patch

from integration.controller_git_fixtures import ControllerGitProcessCase


class ActualControllerGitCases(ControllerGitProcessCase):
    def test_actual_git_snapshot_and_failed_status_write_advance_commit_only_after_successful_retry(self):
        self.assertEqual(self.synchronize(), {"commit": self.before, "applied": 1, "failed": 0})
        self.assertEqual(self.marker(), self.before)
        self.record["generation"] = 2
        following = self.commit_record()
        status_path = self.status / ("a" * 64 + ".json")
        previous = status_path.read_bytes()
        replace = self.controller.os.replace

        def failed_status(source, destination):
            if Path(destination) == status_path:
                raise OSError("Own status replacement failure")
            return replace(source, destination)

        with patch.object(self.controller.os, "replace", side_effect=failed_status), self.assertRaisesRegex(OSError, "Own status"):
            self.synchronize()
        self.assertEqual((self.marker(), status_path.read_bytes()), (self.before, previous))
        self.assertEqual(list(self.status.glob(".status-*")), [])
        self.assertEqual(self.synchronize(), {"commit": following, "applied": 1, "failed": 0})
        self.assertEqual((self.marker(), json.loads(status_path.read_text())["generation"]), (following, 2))
        self.assertEqual(self.git(self.seed, "show", "HEAD:keep.txt"), "Own unrelated Git fixture")

    def test_actual_controller_lock_excludes_second_owner_and_releases_for_next_sync(self):
        self.synchronize()
        count = len(self.fetches)
        with (self.state / "controller.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                self.synchronize()
            self.assertEqual((len(self.fetches), self.marker()), (count, self.before))
        self.assertEqual(self.synchronize()["commit"], self.before)
        self.assertEqual(len(self.fetches), count + 1)

    def test_actual_git_remote_failure_and_nonancestor_reset_preserve_last_applied_commit(self):
        self.synchronize()
        status_path = self.status / ("a" * 64 + ".json")
        original = status_path.read_bytes()
        held = self.root / "held.git"
        self.remote.rename(held)
        try:
            with self.assertRaises(self.error):
                self.synchronize()
            self.assertEqual((self.marker(), status_path.read_bytes()), (self.before, original))
        finally:
            held.rename(self.remote)
        self.git(self.seed, "checkout", "--quiet", "--orphan", "own-reset")
        self.record["generation"] = 2
        reset = self.commit_record()
        self.assertNotEqual(reset, self.before)
        with self.assertRaises(self.error):
            self.synchronize()
        self.assertEqual((self.marker(), status_path.read_bytes()), (self.before, original))

    def test_real_git_symlink_executable_and_oversized_record_never_replace_applied_state(self):
        self.synchronize()
        status_path = self.status / ("a" * 64 + ".json")
        original = status_path.read_bytes()
        for kind in ["symlink", "executable", "oversized"]:
            with self.subTest(kind=kind):
                self.entry.unlink()
                if kind == "symlink":
                    self.entry.symlink_to("../keep.txt")
                else:
                    self.entry.write_text(json.dumps(self.record) if kind == "executable" else "x" * 4097)
                    self.entry.chmod(0o755 if kind == "executable" else 0o644)
                self.commit_current_files()
                with self.assertRaises(self.error):
                    self.synchronize()
                self.assertEqual((self.marker(), status_path.read_bytes()), (self.before, original))
