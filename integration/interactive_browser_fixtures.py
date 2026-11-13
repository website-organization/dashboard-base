import base64
import json
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser import run_browser_step
from app.mock_browser_proof import expected_checks, expected_images
from app.mock_run_checks import publication_version
from app.models import Customer, MockBrowserTask, PortalAcceptance, WebsiteBuild
from app.portal_acceptance_state import acceptance_digest
from integration.interactive_fixtures import InteractiveCase


class InteractiveBrowserCase(InteractiveCase):
    def setUp(self):
        super().setUp()
        self.run = self.start_interactive()
        self.advance_interactive(self.run)
        self.advance_interactive(self.run)
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        self.advance_interactive(self.run)
        self.case = self.interactive_case(self.run)
        self.customer = database.session.get(Customer, self.case.customer_id)
        self.build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == self.customer.id))
        self.build.status, self.build.commit_sha = "PUSHED", "a" * 40
        self.selected = {"build_id": self.build.id, "publication": {"slug": self.case.slug, "commit": "a" * 40, "sequence": 1}}
        self.case.report = {**self.case.report, "initial": self.selected, "updated": self.selected}
        database.session.commit()

    def pending(self, operation, stage):
        self.case.stage = stage
        database.session.commit()
        with self.assertRaises(JobDeferred):
            run_browser_step(self.case.id, operation, publication_version(self.build.id, self.selected["publication"]))
        return database.session.scalar(select(MockBrowserTask).where(MockBrowserTask.case_id == self.case.id, MockBrowserTask.operation == operation))

    def acceptance(self):
        record = PortalAcceptance(
            customer_id=self.customer.id,
            build_id=self.build.id,
            publication=self.selected["publication"],
            artifact={},
            content_sha256=acceptance_digest(self.customer.id, self.build.id, self.selected["publication"], {}),
        )
        database.session.add(record)
        database.session.commit()
        return record

    def response(self, task):
        image = BytesIO()
        Image.new("RGB", (1440, 600), "white").save(image, "JPEG")
        proof = {
            "id": task.id,
            "runId": self.run.id,
            "caseId": self.case.id,
            "operation": task.operation,
            "version": task.version,
            "status": "PASSED",
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": sorted(expected_checks[task.operation]),
            "images": [{"name": name, "content": base64.b64encode(image.getvalue()).decode()} for name in expected_images[task.operation]],
            "error": None,
        }
        path = self.directory / "responses" / (task.id + ".json")
        path.write_text(json.dumps(proof))
        path.chmod(0o600)
        return proof
