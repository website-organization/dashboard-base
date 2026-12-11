from unittest.mock import patch

from sqlalchemy import event, select

from app.database import database
from app.job_timing import job_timing
from app.models import Job, JobLog, WebsiteBuild
from app.routes.jobs import detail_context
from integration.inventory_fixtures import InventoryCase


class JobTimingQueryCases(InventoryCase):
    def test_timing_keeps_workflow_and_individual_intervals_without_global_workflow_ranking(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        root = Job(kind="BUILD", payload={"build_id": build.id}, status="DONE", deduplication_key="own-timing-root")
        database.session.add(root)
        database.session.flush()
        child = Job(kind="PREVIEW", payload={"build_id": build.id}, status="RUNNING", deduplication_key="own-timing-child")
        database.session.add(child)
        database.session.flush()
        database.session.add_all([JobLog(job_id=root.id, event="MANUAL_PAUSE"), JobLog(job_id=child.id, event="MANUAL_RESUME")])
        database.session.commit()
        for identifier in (root.id, child.id):
            row, _, identifiers = detail_context(identifier)
            expected = job_timing(identifiers, row[4])
            statements = []

            def observed(connection, cursor, statement, parameters, context, multiple, statements=statements):
                statements.append(statement.lower())

            event.listen(database.engine, "before_cursor_execute", observed)
            try:
                actual = self.get(f"/api/jobs/{identifier}/timing")
            finally:
                event.remove(database.engine, "before_cursor_execute", observed)
            actual.pop("observed_at")
            expected.pop("observed_at")
            self.assertEqual(actual, expected)
            self.assertFalse(any("row_number()" in statement for statement in statements))
        with patch("app.routes.jobs.workflow_query", side_effect=AssertionError("Global workflow scan")):
            self.assertEqual(self.admin_client.get(f"/api/jobs/{root.id}/timing").status_code, 200)
        self.assertEqual(self.admin_client.get("/api/jobs/2147483648/timing").status_code, 404)
