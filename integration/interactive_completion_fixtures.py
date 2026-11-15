import base64
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image

from app.database import database
from app.interactive_state import save_interactive_control
from app.mock_browser import run_browser_step
from app.models import Domain
from integration.interactive_financial_fixtures import InteractiveFinancialCase


class InteractiveCompletionCase(InteractiveFinancialCase):
    def ready_for_cleanup(self, updates=4):
        self.customer.live = True
        domain = Domain(
            customer_id=self.customer.id,
            hostname="own-interactive-completion.example",
            tls_ready=True,
            publish_state="LIVE",
            active_publication=self.selected["publication"],
        )
        database.session.add(domain)
        save_interactive_control(self.run, updates=updates, status="PAUSED", waiting_for="UPDATE")
        database.session.commit()
        task = self.pending("live", "UPDATE")
        proof = self.response(task)
        images = []
        for name in ["live-desktop", "live-mobile"]:
            output = BytesIO()
            Image.new("RGB", (320 if name.endswith("-mobile") else 1440, 600), "white").save(output, "JPEG")
            images.append({"name": name, "content": base64.b64encode(output.getvalue()).decode()})
        proof["images"], proof["checkedAt"] = images, datetime.now(UTC).isoformat()
        task.proof, task.status = proof, "PASSED"
        self.case.report = {**self.case.report, "updated_live_task_id" if updates else "initial_live_task_id": task.id}
        database.session.commit()
        run_browser_step(self.case.id, "live", task.version)
        return task
