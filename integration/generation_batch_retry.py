import hashlib
import json
from copy import deepcopy

from sqlalchemy import select

from app.agent_context import build_context
from app.database import database
from app.generation_scope import generation_batch_size
from app.models import AuditLog, Job, WebsiteBuild
from app.test_cases.source_fixtures import source_page
from integration.inventory_fixtures import InventoryCase


class GenerationBatchRetryCases(InventoryCase):
    def test_failed_initial_section_without_candidate_retries_through_real_admin_route_without_losing_source(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        pages = []
        for index in range(generation_batch_size + 1):
            url = f"https://own-source.example.invalid/{index}"
            pages.append({**source_page(f"<p>Seite {index}</p>", url), "aliases": [url]})
        source = {"source_url": pages[0]["url"], "pages": pages}
        feedback = {
            "step": "agent-output",
            "issues": [{"path": "index.html", "code": "batch-page-missing"}],
        }
        payload = {"build_id": build.id}
        brief = build_context(payload)[1]
        build.status, build.commit_sha = "VALIDATION_FAILED", None
        build.review = {
            "source": source,
            "generation_next_page": 0,
            "generation_repair_round": 2,
            "repair_round": 2,
            "validation_error": feedback,
            "generation_feedback": feedback,
            "stage": "VALIDATION_FAILED",
            "version": 1,
            "token": "b" * 32,
            "request": hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
        }
        job = Job(kind="BUILD", payload=payload, status="FAILED", attempts=5, deduplication_key="own-failed-initial-section")
        database.session.add(job)
        database.session.commit()
        before = deepcopy(build.review)
        self.assertTrue(self.get(f"/api/jobs/{job.id}")["job"]["can_retry"])
        response = self.admin_client.post(f"/api/jobs/{job.id}/retry", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.json)
        database.session.expire_all()
        self.assertEqual((job.status, job.attempts), ("PENDING", 0))
        self.assertEqual(build.status, "REPAIR_PENDING")
        self.assertEqual(build.review["source"], before["source"])
        self.assertEqual(build.review["request"], before["request"])
        rounds = (build.review["generation_next_page"], build.review["generation_repair_round"], build.review["repair_round"])
        self.assertEqual(rounds, (0, 0, 0))
        self.assertEqual(build.review["feedback"], feedback)
        self.assertIsNone(build.review["validation_error"])
        self.assertNotIn("response", build.review)
        self.assertEqual(database.session.scalar(select(AuditLog).where(AuditLog.action == "RETRY_JOB")).entity, str(job.id))
