from datetime import UTC, datetime, timedelta

from sqlalchemy import event

from app.agent_context import AgentRequestError
from app.build_fencing import build_publication_guard
from app.build_progress import BuildAlreadyRunning, BuildProgress, JobLeaseLost, build_lock
from app.database import database
from app.models import Job, JobLog, Target, WebsiteAsset, WebsiteBuild
from integration.build_fixtures import ActualBuildCase
from integration.fixtures import approved_customer


class ActualBuildProgressCases(ActualBuildCase):
    def test_saved_build_substeps_survive_progress_reconstruction_with_same_times(self):
        self.progress.save("SOURCE_CAPTURE")
        self.progress.save("SOURCE_READY")
        restarted = BuildProgress(self.payload)
        self.assertEqual(restarted.state["build_steps"], self.progress.state["build_steps"])
        self.assertEqual(restarted.state["build_steps"]["original_pages"]["status"], "PASSED")
        self.assertIsNotNone(restarted.state["build_steps"]["original_pages"]["finished_at"])
        self.assertNotIn("rebuild_plan", restarted.state["build_steps"])

    def test_progress_restart_retains_request_token_candidate_commit_and_history(self):
        original = dict(self.progress.state)
        self.progress.save("COMMITTED", commit_sha="b" * 40)
        restarted = BuildProgress(self.payload)
        self.assertEqual(restarted.marker, self.progress.marker)
        self.assertEqual(restarted.state["request"], original["request"])
        self.assertEqual(restarted.state["stage"], "COMMITTED")
        self.assertEqual(restarted.state["commit_sha"], "b" * 40)
        statements = []

        def observed_query(connection, cursor, statement, parameters, context, multiple):
            statements.append(statement)

        event.listen(database.engine, "before_cursor_execute", observed_query)
        try:
            restarted.verify()
        finally:
            event.remove(database.engine, "before_cursor_execute", observed_query)
        consent_queries = [statement for statement in statements if "JOIN targets" in statement]
        self.assertEqual(len(consent_queries), 1)
        self.assertNotIn("website_builds.review", consent_queries[0])
        self.assertEqual(
            [entry.event for entry in database.session.query(JobLog).order_by(JobLog.id)], ["STARTED:1", "BUILD:PENDING", "BUILD:COMMITTED"]
        )

    def test_changed_consent_or_original_brief_prevents_resume_and_progress_mutation(self):
        target = database.session.get(Target, self.customer.target_id)
        original = dict(self.progress.state)
        for attribute, value in [("url", "https://changed.example.org/"), ("email_approved", False), ("telephone_status", "PENDING")]:
            previous = getattr(target, attribute)
            setattr(target, attribute, value)
            database.session.commit()
            with self.subTest(attribute=attribute):
                with self.assertRaises(AgentRequestError):
                    self.progress.save("PUSHED", commit_sha="c" * 40)
                database.session.rollback()
                with self.assertRaises(AgentRequestError):
                    BuildProgress(self.payload)
                database.session.rollback()
                self.assertEqual(database.session.get(WebsiteBuild, self.payload["build_id"]).review, original)
            setattr(target, attribute, previous)
            database.session.commit()

    def test_expired_lease_and_rotated_token_prevent_actual_push(self):
        job = database.session.get(Job, self.job_id)
        for changes in [{"lease_until": datetime.now(UTC) - timedelta(seconds=1)}, {"lease_token": "f" * 32}, {"status": "CANCELED"}]:
            original = {key: getattr(job, key) for key in changes}
            for key, value in changes.items():
                setattr(job, key, value)
            database.session.commit()
            with self.subTest(changes=list(changes)), self.repository() as repository:
                with self.assertRaises(JobLeaseLost):
                    self.publish(repository)
                database.session.rollback()
                self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
            for key, value in original.items():
                setattr(job, key, value)
            database.session.commit()

    def test_publication_guard_rechecks_lease_after_candidate_commit_is_saved(self):
        candidates = []

        def save_candidate(commit):
            self.progress.save("COMMITTED", commit_sha=commit)
            candidates.append(commit)
            database.session.get(Job, self.job_id).lease_until = datetime.now(UTC) - timedelta(seconds=1)
            database.session.commit()

        with self.repository() as repository, self.assertRaises(JobLeaseLost):
            self.publish(repository, save=save_candidate)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        self.assertEqual(database.session.get(WebsiteBuild, self.payload["build_id"]).status, "COMMITTED")
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)

    def test_guard_rolls_back_partial_state_and_releases_actual_row_locks(self):
        original = self.customer.preview_status
        with self.assertRaisesRegex(ValueError, "Own partial failure"), build_publication_guard(self.progress):
            self.customer.preview_status = "EXPIRED"
            database.session.flush()
            raise ValueError("Own partial failure")
        self.assertEqual(self.customer.preview_status, original)
        with build_publication_guard(self.progress):
            self.progress.verify(lock=True)
        with self.assertRaises(JobLeaseLost), build_publication_guard(self.progress):
            self.customer.preview_status = "EXPIRED"
            database.session.get(Job, self.job_id).lease_until = datetime.now(UTC) - timedelta(seconds=1)
            database.session.flush()
        self.assertEqual(self.customer.preview_status, original)
        self.progress.verify()

    def test_completed_build_enqueues_one_preview_and_clears_only_own_asset_bytes(self):
        foreign = approved_customer(2)
        foreign_build = database.session.query(WebsiteBuild).filter_by(customer_id=foreign.id).one()
        assets = []
        for build_id in [self.payload["build_id"], foreign_build.id]:
            asset = WebsiteAsset(
                build_id=build_id,
                path="own.png",
                source_url="https://own-source.example.invalid/own.png",
                content_type="image/png",
                source_sha256="a" * 64,
                sha256="b" * 64,
                content=b"Own retained bytes",
            )
            database.session.add(asset)
            assets.append(asset)
        database.session.commit()
        self.progress.complete("d" * 40, "e" * 40)
        pushed = self.progress.state["pushed_at"]
        self.progress.complete("d" * 40, "e" * 40)
        self.assertEqual(self.progress.state["pushed_at"], pushed)
        self.assertEqual((assets[0].content, assets[1].content), (None, b"Own retained bytes"))
        jobs = database.session.query(Job).filter_by(kind="PREVIEW").all()
        self.assertEqual([job.payload for job in jobs], [self.payload])
        build = database.session.get(WebsiteBuild, self.payload["build_id"])
        self.assertEqual((build.status, build.commit_sha, build.review["source_tree"]), ("PUSHED", "d" * 40, "e" * 40))

    def test_actual_advisory_build_lock_blocks_second_holder_and_releases_after_error(self):
        with build_lock(self.payload["build_id"]), self.assertRaises(BuildAlreadyRunning), build_lock(self.payload["build_id"]):
            self.fail("Second actual advisory holder acquired the build lock")
        with self.assertRaisesRegex(ValueError, "Own locked failure"), build_lock(self.payload["build_id"]):
            raise ValueError("Own locked failure")
        with build_lock(self.payload["build_id"]):
            self.progress.verify()
