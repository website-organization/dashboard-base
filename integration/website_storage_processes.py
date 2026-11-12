import time

from integration.website_shared_process_fixtures import WebsiteProcessCase


class ActualWebsiteStorageProcessCases(WebsiteProcessCase):
    def test_two_actual_publishers_wait_on_same_real_lock_and_newest_sequence_wins_in_either_order(self):
        self.artifact()
        second = self.root / "own-second-workspace"
        self.artifact(version="c" * 40, sequence=8, content=b"Own concurrently published next page", workspace=second)
        markers = [self.root / ("own-publisher-" + str(number)) for number in (1, 2)]
        with self.storage_rules.site_lock(self.store, "own-site"):
            first = self.launch("publish.py", ["own-site", "a" * 40, self.store, 7], mode="observe-lock", marker=markers[0])
            last = self.launch("publish.py", ["own-site", "c" * 40, self.store, 8], second, "observe-lock", markers[1])
            deadline = time.monotonic() + 10
            while not all(marker.exists() for marker in markers) and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(all(marker.is_file() for marker in markers))
            self.assertIsNone(first.poll())
            self.assertIsNone(last.poll())
            self.assertFalse((self.store / "own-site/current").exists())
        self.finish(first)
        self.finish(last)
        self.assertEqual(self.active(), (8, "c" * 40))
        self.assertEqual((self.store / "own-site/current/index.html").read_bytes(), b"Own concurrently published next page")
        self.assert_no_partial_files()

    def test_actual_slug_lock_blocks_same_site_while_other_site_can_publish(self):
        self.artifact()
        self.artifact(slug="own-second-site", version="c" * 40, sequence=8)
        marker = self.root / "own-lock-attempt"
        with self.storage_rules.site_lock(self.store, "own-site"):
            blocked = self.launch("publish.py", ["own-site", "a" * 40, self.store, 7], mode="observe-lock", marker=marker)
            deadline = time.monotonic() + 10
            while not marker.exists() and blocked.poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(marker.is_file(), "Actual child never reached the real per-site lock")
            self.assertIsNone(blocked.poll())
            self.assertFalse((self.store / "own-site/current").exists())
            with self.subTest(other_slug_proceeds_while_first_locked=True):
                self.publish(slug="own-second-site", version="c" * 40, sequence=8)
                self.assertEqual(self.active("own-second-site"), (8, "c" * 40))
                self.assertIsNone(blocked.poll())
        with self.subTest(same_slug_proceeds_after_unlock=True):
            self.finish(blocked)
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assert_no_partial_files()

    def test_actual_delete_requires_exact_confirmation_and_preserves_immutable_recovery_copy(self):
        self.artifact()
        self.publish()
        site = self.store / "own-site"
        before = self.storage_rules.digest_tree((site / "current").resolve())
        first = (site / ".first-published-at").read_bytes()
        with self.subTest(wrong_confirmation_preserves_site=True):
            self.finish(self.launch("delete_published.py", ["own-site", self.store, "DELETE:own-other-site"]), False)
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assertFalse((self.store / ".deleted").exists())
        with self.subTest(exact_confirmation_archives_site=True):
            self.finish(self.launch("delete_published.py", ["own-site", self.store, "DELETE:own-site"]))
            self.assertFalse(site.exists())
            archives = list((self.store / ".deleted").iterdir())
            self.assertEqual(len(archives), 1)
            self.assertTrue(archives[0].name.startswith("own-site-"))
            self.assertEqual(self.storage_rules.digest_tree((archives[0] / "current").resolve()), before)
            self.assertEqual((archives[0] / ".first-published-at").read_bytes(), first)
        with self.subTest(repeated_delete_preserves_archive=True):
            self.finish(self.launch("delete_published.py", ["own-site", self.store, "DELETE:own-site"]), False)
            self.assertEqual(list((self.store / ".deleted").iterdir()), archives)
            self.assertEqual(self.storage_rules.digest_tree((archives[0] / "current").resolve()), before)
        with self.subTest(linked_site_is_never_deleted=True):
            site.symlink_to(self.foreign, target_is_directory=True)
            self.finish(self.launch("delete_published.py", ["own-site", self.store, "DELETE:own-site"]), False)
            self.assertTrue(site.is_symlink())
            self.assertEqual(list((self.store / ".deleted").iterdir()), archives)
