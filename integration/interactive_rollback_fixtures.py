import base64
import secrets
from datetime import UTC, datetime, timedelta
from io import BytesIO

from PIL import Image

from app.database import database
from app.interactive_setup import ensure_interactive_setup
from app.models import MockBrowserTask, MockRun, MockRunSite, Target
from app.website_publication import published_website
from integration.fixtures import actors
from integration.update_rollback_fixtures import UpdateRollbackCase


class InteractiveRollbackCase(UpdateRollbackCase):
    fixture_slug = "target-mock-site-03"

    def setUp(self):
        super().setUp()
        admin, _ = actors()
        site = ensure_interactive_setup(admin.id)
        target = database.session.get(Target, site.target_id)
        target.email_approved, target.telephone_status, target.consent_at = True, "EMAIL_APPROVED", datetime.now(UTC)
        self.customer.target_id = target.id
        self.run = MockRun(
            id=secrets.token_hex(16),
            requested_by=admin.id,
            request_key=secrets.token_hex(16),
            status="RUNNING",
            report={
                "interactive": {
                    "mode": "INTERACTIVE",
                    "status": "RUNNING",
                    "revision": 0,
                    "continue_revision": None,
                    "branch_index": 0,
                    "branches": [],
                    "admin_changes": 0,
                    "updates": 0,
                    "events": [],
                }
            },
        )
        database.session.add(self.run)
        database.session.flush()
        publication = published_website(self.customer.slug)
        selected = {"build_id": self.progress.build_id - 1, "publication": {**publication, "commit": self.base}}
        self.case = MockRunSite(
            run_id=self.run.id,
            slug=self.customer.slug,
            customer_id=self.customer.id,
            stage="UPDATED_BUILD",
            report={"initial": selected, "update_request_id": self.portal.update_request_id},
        )
        database.session.add(self.case)
        database.session.flush()
        self.version = f"{self.progress.build_id}:{self.rejected}:{publication['sequence']}"
        self.task = MockBrowserTask(
            id=secrets.token_hex(16),
            case_id=self.case.id,
            operation="review",
            version=self.version,
            status="FAILED",
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
        database.session.add(self.task)
        database.session.flush()
        image = BytesIO()
        Image.new("RGB", (1440, 600), "white").save(image, "JPEG")
        self.task.proof = {
            "id": self.task.id,
            "runId": self.run.id,
            "caseId": self.case.id,
            "operation": "review",
            "version": self.version,
            "status": "FAILED",
            "error": "TEXT_CLIPPED",
            "checks": [],
            "checkedAt": datetime.now(UTC).isoformat(),
            "images": [{"name": "preview-desktop", "content": base64.b64encode(image.getvalue()).decode()}],
        }
        database.session.commit()
