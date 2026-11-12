from integration.website_shared_process_fixtures import WebsiteProcessCase


class ActualWebsitePublicationProcessCases(WebsiteProcessCase):
    def test_actual_publication_replay_stale_sequence_and_collision_preserve_exact_current_and_other_site(self):
        source = self.artifact()
        (source / "nested").mkdir()
        (source / "nested/own.txt").write_bytes(b"Own nested artifact")
        site = self.store / "own-site"
        with self.subTest(first_publication=True):
            self.publish()
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assertEqual((site / "current/index.html").read_bytes(), b"Own page")
        first = (site / ".first-published-at").read_bytes()
        original = self.storage_rules.digest_tree(site / "releases" / ("000000000007-" + "a" * 40))
        with self.subTest(identical_replay=True):
            self.publish()
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assertEqual((site / ".first-published-at").read_bytes(), first)
        with self.subTest(same_version_cannot_change_bytes=True):
            self.artifact(content=b"Changed invalid bytes")
            _, error = self.publish(success=False)
            self.assertIn("unveränderlich", error)
            self.assertEqual((site / "current/index.html").read_bytes(), b"Own page")
        with self.subTest(new_version=True):
            self.artifact(version="c" * 40, sequence=8, content=b"Own new page")
            self.publish(version="c" * 40, sequence=8)
            self.assertEqual(self.active(), (8, "c" * 40))
            self.assertEqual((site / "current/index.html").read_bytes(), b"Own new page")
        with self.subTest(stale_version_never_overwrites=True):
            self.artifact(version="d" * 40, sequence=6, content=b"Own stale page")
            self.publish(version="d" * 40, sequence=6)
            self.assertEqual(self.active(), (8, "c" * 40))
            self.assertFalse((site / "releases" / ("000000000006-" + "d" * 40)).exists())
        with self.subTest(same_sequence_other_commit=True):
            self.artifact(version="e" * 40, sequence=8)
            self.publish(version="e" * 40, sequence=8, success=False)
            self.assertEqual(self.active(), (8, "c" * 40))
        self.assertEqual(self.storage_rules.digest_tree(site / "releases" / ("000000000007-" + "a" * 40)), original)
        self.assertEqual((site / ".first-published-at").read_bytes(), first)
        self.assert_no_partial_files()
        for version, sequence in [("A" * 40, 8), ("c" * 40, -1)]:
            with self.subTest(invalid_version_or_sequence=(version, sequence)):
                _, error = self.publish(version=version, sequence=sequence, success=False)
                self.assertIn("Commit-SHA und numerische Veröffentlichungsfolge erforderlich", error)
                self.assertEqual(self.active(), (8, "c" * 40))
        self.artifact(version="c" * 40, sequence=8, content=b"Own new page")
        for target, held in [(site, self.store / "own-held-site"), (site / "releases", site / "own-held-releases")]:
            with self.subTest(linked_storage=target.name):
                target.rename(held)
                target.symlink_to(self.foreign, target_is_directory=True)
                try:
                    _, error = self.publish(version="c" * 40, sequence=8, success=False)
                    self.assertIn("Speicher darf kein Symlink sein", error)
                    self.assertTrue(target.is_symlink())
                finally:
                    target.unlink()
                    held.rename(target)
                self.assertEqual(self.active(), (8, "c" * 40))

    def test_actual_failure_before_current_switch_retains_previous_site_and_retry_uses_unchanged_prepared_release(self):
        self.artifact()
        self.publish()
        site = self.store / "own-site"
        first = (site / ".first-published-at").read_bytes()
        self.artifact(version="c" * 40, sequence=8, content=b"Own prepared next page")
        with self.subTest(incomplete_transfer_is_not_switched=True):
            _, error = self.publish(version="c" * 40, sequence=8, success=False, mode="copy-corruption")
            self.assertIn("Artefaktübertragung ist unvollständig", error)
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assertEqual((site / "current/index.html").read_bytes(), b"Own page")
            self.assertFalse((site / "releases" / ("000000000008-" + "c" * 40)).exists())
            self.assertEqual((site / ".first-published-at").read_bytes(), first)
            self.assert_no_partial_files()
        with self.subTest(controlled_switch_failure=True):
            _, error = self.publish(version="c" * 40, sequence=8, success=False, mode="switch-failure")
            self.assertIn("Own controlled current-switch failure", error)
            self.assertEqual(self.active(), (7, "a" * 40))
            self.assertEqual((site / "current/index.html").read_bytes(), b"Own page")
            self.assert_no_partial_files()
        prepared = self.storage_rules.digest_tree(site / "releases" / ("000000000008-" + "c" * 40))
        with self.subTest(retry_same_prepared_release=True):
            self.publish(version="c" * 40, sequence=8)
            self.assertEqual(self.active(), (8, "c" * 40))
            self.assertEqual((site / "current/index.html").read_bytes(), b"Own prepared next page")
            self.assertEqual(self.storage_rules.digest_tree(site / "releases" / ("000000000008-" + "c" * 40)), prepared)
            self.assertEqual((site / ".first-published-at").read_bytes(), first)
            self.assert_no_partial_files()
