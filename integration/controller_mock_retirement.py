from unittest.mock import patch

from integration.controller_retirement_fixtures import ControllerRetirementCase


class ActualControllerMockRetirementCases(ControllerRetirementCase):
    def test_third_interactive_mock_is_retired_only_when_disabled_and_preserves_both_existing_mock_sites(self):
        fixture = self.fixture("third-interactive")
        originals = [self.add_site(fixture, f"target-mock-site-{number}") for number in ("01", "02")]
        original_bytes = [self.archive_rules.tree_manifest(value.release) for value in originals]
        third = self.add_site(fixture, "target-mock-site-03")
        host = "live-target-mock-site-03.bievjucs-websites.de"
        records = {
            "active": {"hostname": host, "enabled": True, "artifact": third.descriptor},
            "disabled": {"hostname": host, "enabled": False, "artifact": None},
        }
        self.retirement.retire_disabled_mocks(records, fixture.storage, fixture.state)
        self.assertTrue(third.release.is_dir())
        del records["active"]
        for _ in range(2):
            self.retirement.retire_disabled_mocks(records, fixture.storage, fixture.state)
            self.assertFalse(third.site.exists())
            self.assertFalse(third.manifest.exists())
            self.assertEqual([self.archive_rules.tree_manifest(value.release) for value in originals], original_bytes)
            self.assertTrue(all(value.manifest.is_file() for value in originals))
            self.assert_foreign_preserved(fixture)

    def test_only_inactive_fixed_mock_is_removed_and_repeated_disabled_records_are_safe(self):
        fixture = self.fixture("owned-retirement")
        first = self.add_site(fixture)
        second = self.add_site(fixture, "target-mock-site-02")
        host1, host2 = [f"live-target-mock-site-{number}.bievjucs-websites.de" for number in ["01", "02"]]
        records = {
            "a": {"hostname": host1, "enabled": True, "artifact": first.descriptor},
            "b": {"hostname": host1, "enabled": False, "artifact": None},
            "c": {"hostname": host2, "enabled": False, "artifact": None},
            "d": {"hostname": host2, "enabled": False, "artifact": None},
            "e": {"hostname": "own-other-customer.example.org", "enabled": False, "artifact": None},
        }
        original = self.archive_rules.tree_manifest(first.release)
        self.retirement.retire_disabled_mocks(records, fixture.storage, fixture.state)
        self.assertEqual(self.archive_rules.tree_manifest(first.release), original)
        self.assertTrue(first.manifest.is_file())
        self.assertFalse(second.site.exists())
        self.assertFalse(second.manifest.exists())
        self.assert_foreign_preserved(fixture)
        self.retirement.retire_disabled_mocks(records, fixture.storage, fixture.state)
        self.assertEqual(self.archive_rules.tree_manifest(first.release), original)
        del records["a"]
        self.retirement.retire_disabled_mocks(records, fixture.storage, fixture.state)
        self.assertFalse(first.site.exists())
        self.assertFalse(first.manifest.exists())
        self.assertEqual(list((fixture.storage / ".retiring-mocks").iterdir()), [])
        self.assert_foreign_preserved(fixture)

    def test_unknown_site_extra_files_untracked_releases_or_invalid_proof_never_delete_any_site(self):
        for problem in ["unknown-slug", "extra-file", "untracked-release", "changed-bytes", "weak-manifest", "linked-manifest"]:
            with self.subTest(problem=problem):
                fixture = self.fixture(problem)
                candidate = self.add_site(fixture)
                slug = candidate.descriptor["slug"]
                if problem == "unknown-slug":
                    slug = fixture.foreign.name
                elif problem == "extra-file":
                    (candidate.site / "keep.txt").write_bytes(b"Foreign extra entry must remain")
                elif problem == "untracked-release":
                    (candidate.releases / ("000000000002-" + "b" * 40)).mkdir()
                elif problem == "changed-bytes":
                    (candidate.release / "index.html").write_bytes(b"Own changed bytes must remain")
                elif problem == "weak-manifest":
                    candidate.manifest.chmod(0o644)
                else:
                    held = candidate.manifest.with_suffix(".held")
                    candidate.manifest.rename(held)
                    candidate.manifest.symlink_to(held)
                files = {str(path.relative_to(candidate.site)): path.read_bytes() for path in candidate.site.rglob("*") if path.is_file()}
                with self.assertRaises(self.error):
                    self.retirement.retire_mock_site(fixture.storage, fixture.state, slug)
                self.assertTrue(candidate.site.is_dir())
                self.assertEqual(
                    {str(path.relative_to(candidate.site)): path.read_bytes() for path in candidate.site.rglob("*") if path.is_file()}, files
                )
                self.assertTrue(candidate.manifest.exists())
                self.assert_foreign_preserved(fixture)

    def test_interrupted_removal_after_atomic_move_resumes_without_losing_proof_or_touching_other_customer(self):
        fixture = self.fixture("interrupted")
        candidate = self.add_site(fixture)
        original = self.archive_rules.tree_manifest(candidate.release)
        with (
            patch.object(self.retirement.shutil, "rmtree", side_effect=OSError("Own interrupted deletion")) as removal,
            self.assertRaisesRegex(OSError, "Own interrupted"),
        ):
            self.retirement.retire_mock_site(fixture.storage, fixture.state, candidate.descriptor["slug"])
        pending = fixture.storage / ".retiring-mocks" / (candidate.descriptor["slug"] + "-" + candidate.release.name)
        removal.assert_called_once_with(pending)
        self.assertFalse(candidate.release.exists())
        self.assertEqual(self.archive_rules.tree_manifest(pending), original)
        self.assertTrue(candidate.manifest.is_file())
        self.assert_foreign_preserved(fixture)
        for _ in range(2):
            self.retirement.retire_mock_site(fixture.storage, fixture.state, candidate.descriptor["slug"])
            self.assertFalse(candidate.site.exists())
            self.assertFalse(pending.exists())
            self.assertFalse(candidate.manifest.exists())
            self.assert_foreign_preserved(fixture)
