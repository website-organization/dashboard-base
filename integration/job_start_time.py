from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import database
from app.models import Job, JobAttempt, JobLog, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class JobStartTimeCases(InventoryCase):
    def test_repeated_attempts_and_correction_jobs_keep_the_original_start(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        first = datetime.now(UTC) - timedelta(minutes=15)
        latest = first + timedelta(minutes=5)
        root = Job(kind="BUILD", deduplication_key="own-start-root", payload={"build_id": build.id}, status="RUNNING", started_at=latest)
        database.session.add(root)
        database.session.flush()
        for number, started in enumerate([first, latest], 1):
            database.session.add(JobAttempt(job_id=root.id, number=number, started_at=started, result="RUNNING"))
        database.session.commit()
        listing = self.get("/api/jobs", view="RUNNING")["items"][0]
        details = self.get(f"/api/jobs/{root.id}", compact="true")["job"]
        self.assertEqual(
            tuple(datetime.fromisoformat(value) for value in [listing["at"], listing["started_at"], details["started_at"]]), (first,) * 3
        )
        self.assertEqual(database.session.get(Job, root.id).started_at, latest)
        root.status = "DONE"
        repair = Job(
            kind="BUILD",
            deduplication_key="own-start-repair",
            payload={"build_id": build.id},
            status="RUNNING",
            started_at=latest + timedelta(minutes=4),
        )
        database.session.add(repair)
        database.session.commit()
        row = self.get("/api/jobs", view="RUNNING")["items"][0]
        self.assertEqual(row["id"], root.id)
        self.assertEqual(datetime.fromisoformat(row["at"]), first)
        technical = self.get(f"/api/jobs/{root.id}", compact="true")["workflow"]
        self.assertEqual(next(item for item in technical if item["id"] == repair.id)["started_at"], repair.started_at.isoformat())
        repair.status, repair.paused = "PENDING", True
        database.session.commit()
        waiting = self.get("/api/jobs", view="WAITING")["items"][0]
        self.assertEqual(datetime.fromisoformat(waiting["started_at"]), first)
        repair.status, repair.paused = "RUNNING", False
        repair.started_at = latest + timedelta(minutes=6)
        database.session.commit()
        self.assertEqual(datetime.fromisoformat(self.get(f"/api/jobs/{root.id}", compact="true")["job"]["at"]), first)

    def test_legacy_start_logs_are_used_without_inventing_a_start_for_unstarted_jobs(self):
        first = datetime.now(UTC) - timedelta(minutes=10)
        legacy = Job(kind="SYSTEM_MAIL", payload={}, deduplication_key="own-start-legacy", status="RUNNING", started_at=first + timedelta(minutes=2))
        pending = Job(kind="SYSTEM_MAIL", payload={}, deduplication_key="own-start-unstarted", status="PENDING")
        database.session.add_all([legacy, pending])
        database.session.flush()
        database.session.add(JobLog(job_id=legacy.id, event="STARTED:1", created_at=first))
        database.session.commit()
        running = self.get("/api/jobs", view="RUNNING", include_system="true")["items"][0]
        self.assertEqual(datetime.fromisoformat(running["started_at"]), first)
        waiting = self.get("/api/jobs", view="WAITING", include_system="true")["items"][0]
        self.assertIsNone(waiting["started_at"])
