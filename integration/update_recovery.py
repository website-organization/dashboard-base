from copy import deepcopy

from app.build_progress import JobLeaseLost
from app.database import database
from app.models import Job, WebsiteAsset, WebsiteBuild
from app.runner_commands import RunnerCommandError
from app.update_queue import UpdateUnavailable
from app.update_rebase import restart_update, restore_published_update
from integration.update_recovery_fixtures import UpdateRecoveryCase


class ActualUpdateRecoveryCases(UpdateRecoveryCase):
    def test_actual_git_rebase_resets_only_owned_assets_and_keeps_bounded_prior_validation_state(self):
        previous = self.source.git(self.source.remote, "rev-parse", "main")
        site = self.seed / "all_websites" / self.customer.slug / "index.html"
        site.write_text("Own concurrent newer website")
        current = self.commit_seed("Own later source version")
        self.progress.save("COMMITTED", base_sha=previous, commit_sha="c" * 40, response={"files": []}, rebase_history=[])
        saved = {key: deepcopy(value) for key, value in self.progress.state.items() if key != "rebase_history"}
        marker = self.progress.marker
        foreign_id = self.assets[1].id
        with self.repository(changed=False) as repository:
            self.assertEqual(repository.git("rev-parse", "HEAD"), current)
            with self.subTest(actual_ancestor_rebase=True):
                restart_update(self.progress, repository)
                self.assertEqual(self.progress.marker, marker)
                self.assertEqual(self.progress.state["stage"], "PENDING")
                self.assertEqual(self.progress.state["rebase_history"], [saved])
                self.assertNotIn("response", self.progress.state)
                self.assertIsNone(database.session.get(WebsiteBuild, self.progress.build_id).commit_sha)
                self.assertEqual(database.session.query(WebsiteAsset).filter_by(build_id=self.progress.build_id).count(), 0)
                self.assertEqual(database.session.get(WebsiteAsset, foreign_id).content, b"Own cached bytes")
                self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), current)
            with self.subTest(second_rebase_preserves_both_snapshots=True):
                self.progress.save("COMMITTED", base_sha=previous, commit_sha="d" * 40)
                restart_update(self.progress, repository)
                self.assertEqual(len(self.progress.state["rebase_history"]), 2)
                self.assertEqual(self.progress.state["rebase_history"][0], saved)
            with self.subTest(third_rebase_is_rejected_without_mutation=True):
                self.progress.save("COMMITTED", base_sha=previous, commit_sha="e" * 40)
                before = deepcopy(self.progress.state)
                with self.assertRaises(UpdateUnavailable):
                    restart_update(self.progress, repository)
                self.assertEqual(self.progress.state, before)
                self.assertEqual(database.session.get(WebsiteAsset, foreign_id).content, b"Own cached bytes")

    def test_unrelated_git_history_and_lost_lease_preserve_current_commit_assets_and_recovery_snapshots(self):
        current = self.source.git(self.source.remote, "rev-parse", "main")
        with self.repository(changed=False) as repository:
            tree = repository.git("rev-parse", current + "^{tree}")
            parent = repository.git("rev-parse", current + "^")
            divergent = repository.git("commit-tree", tree, "-p", parent, "-m", "Own divergent prior update")
            for previous, error in [(None, UpdateUnavailable), ("f" * 40, RunnerCommandError), (divergent, UpdateUnavailable)]:
                with self.subTest(previous_source=previous):
                    self.progress.save("COMMITTED", base_sha=previous, commit_sha="c" * 40)
                    before = deepcopy(self.progress.state)
                    with self.assertRaises(error):
                        restart_update(self.progress, repository)
                    self.assertEqual(self.progress.state, before)
                    self.assertEqual(database.session.query(WebsiteAsset).count(), 2)
            self.progress.save("COMMITTED", base_sha=current, commit_sha="c" * 40)
            before = deepcopy(self.progress.state)
            database.session.get(Job, self.job_id).lease_token = "f" * 32
            database.session.commit()
            with self.subTest(lost_lease_cannot_delete_assets=True), self.assertRaises(JobLeaseLost):
                restart_update(self.progress, repository)
            database.session.rollback()
            self.assertEqual(database.session.query(WebsiteAsset).count(), 2)
            self.assertEqual(database.session.get(WebsiteBuild, self.progress.build_id).review, before)
            self.assertEqual(database.session.get(WebsiteBuild, self.progress.build_id).commit_sha, "c" * 40)

    def test_published_update_restores_only_matching_prior_snapshot_without_persisting_unrelated_history(self):
        original = deepcopy(self.progress.state)
        archived = {**original, "stage": "COMMITTED", "commit_sha": "b" * 40, "response": {"files": []}}
        self.progress.save("COMMITTED", commit_sha="c" * 40, rebase_history=[archived])
        persisted = deepcopy(self.progress.state)
        with self.subTest(current_commit_is_noop=True):
            restore_published_update(self.progress, "c" * 40)
            self.assertEqual(self.progress.state, persisted)
        with self.subTest(unknown_commit_cannot_select_history=True), self.assertRaises(UpdateUnavailable):
            restore_published_update(self.progress, "d" * 40)
        self.assertEqual(self.progress.state, persisted)
        with self.subTest(exact_previous_commit_restores_matching_validation=True):
            restore_published_update(self.progress, "b" * 40)
            self.assertEqual(self.progress.state, archived)
            self.assertEqual(database.session.get(WebsiteBuild, self.progress.build_id).review, persisted)
        with self.subTest(initial_build_does_not_select_update_history=True):
            self.progress.brief = {key: value for key, value in self.progress.brief.items() if key != "update_request_id"}
            restore_published_update(self.progress, "d" * 40)
            self.assertEqual(self.progress.state, archived)
