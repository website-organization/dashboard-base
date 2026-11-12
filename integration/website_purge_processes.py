from integration.website_shared_process_fixtures import WebsiteProcessCase


class ActualWebsitePurgeProcessCases(WebsiteProcessCase):
    def purge(self, version="c" * 40, sequence=8, success=True, confirmation=None):
        confirmation = confirmation or f"PURGE:own-site:{sequence}:{version}"
        return self.finish(self.launch("purge_demo.py", ["own-site", version, sequence, self.store, confirmation]), success)

    def test_actual_purge_is_version_bound_removes_all_owned_releases_and_archives_and_is_repeatable(self):
        self.artifact()
        self.publish()
        self.finish(self.launch("delete_published.py", ["own-site", self.store, "DELETE:own-site"]))
        self.artifact()
        self.publish()
        self.artifact(version="c" * 40, sequence=8, content=b"Own latest page")
        self.publish(version="c" * 40, sequence=8)
        site = self.store / "own-site"
        release = site / "releases" / ("000000000008-" + "c" * 40)
        before = self.storage_rules.digest_tree(release)
        archives = self.store / ".deleted"
        unrelated = archives / ("own-other-site-" + "f" * 32)
        unrelated.mkdir()
        (unrelated / "index.html").write_bytes(b"Own unrelated archived page")
        unrelated_before = self.storage_rules.digest_tree(unrelated)
        with self.subTest(stale_version_preserves_every_release_and_archive=True):
            self.purge(version="a" * 40, sequence=7, success=False)
            self.assertEqual(self.active(), (8, "c" * 40))
            self.assertEqual(self.storage_rules.digest_tree(release), before)
            self.assertEqual(len(list((site / "releases").iterdir())), 2)
            self.assertEqual(len(list(archives.iterdir())), 2)
        with self.subTest(wrong_confirmation_preserves_latest=True):
            self.purge(confirmation="PURGE:own-other-site:8:" + "c" * 40, success=False)
            self.assertEqual(self.active(), (8, "c" * 40))
        with self.subTest(exact_version_removes_all_own_artifacts=True):
            self.purge()
            self.assertFalse(site.exists())
            self.assertEqual(list((self.store / ".retiring").iterdir()), [])
            self.assertEqual(list(archives.iterdir()), [unrelated])
            self.assertEqual(self.storage_rules.digest_tree(unrelated), unrelated_before)
        with self.subTest(repeated_cleanup_is_idempotent=True):
            self.purge()
            self.assertFalse(site.exists())
            self.assertEqual(list(archives.iterdir()), [unrelated])
            self.assertEqual(self.storage_rules.digest_tree(unrelated), unrelated_before)

    def test_actual_purge_rejects_linked_site_retirement_target_and_conflicting_pending_retirement(self):
        self.artifact()
        self.publish()
        site = self.store / "own-site"
        retiring = self.store / ".retiring"
        with self.subTest(linked_retirement_directory=True):
            retiring.symlink_to(self.foreign, target_is_directory=True)
            self.purge(version="a" * 40, sequence=7, success=False)
            self.assertEqual(self.active(), (7, "a" * 40))
            retiring.unlink()
        retiring.mkdir()
        target = retiring / ("own-site-000000000007-" + "a" * 40)
        with self.subTest(linked_retirement_target=True):
            target.symlink_to(self.foreign, target_is_directory=True)
            self.purge(version="a" * 40, sequence=7, success=False)
            self.assertEqual(self.active(), (7, "a" * 40))
            target.unlink()
        with self.subTest(conflicting_pending_retirement_preserves_both=True):
            target.mkdir()
            (target / "index.html").write_bytes(b"Own pending retired page")
            pending = self.storage_rules.digest_tree(target)
            self.purge(version="a" * 40, sequence=7, success=False)
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assertEqual(self.storage_rules.digest_tree(target), pending)
        with self.subTest(linked_site=True):
            held = self.store / "own-held-site"
            site.rename(held)
            site.symlink_to(self.foreign, target_is_directory=True)
            self.purge(version="a" * 40, sequence=7, success=False)
            self.assertTrue(site.is_symlink())
            self.assertEqual(self.active("own-held-site"), (7, "a" * 40))
