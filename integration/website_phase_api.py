from sqlalchemy import delete, event, insert

from app.database import database
from app.models import Job, JobLog
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualWebsitePhaseApiCases(E2ESequenceCase):
    def test_actual_phase_log_api_is_admin_only_run_scoped_bounded_and_readonly_with_unknown_legacy_timing(self):
        run = self.website(401)
        own = Job(kind="MOCK_RUN", deduplication_key="mock-run:" + run.id, payload={"run_id": run.id}, status="DONE")
        foreign = Job(kind="MOCK_RUN", deduplication_key="foreign-mock-run:" + run.id, payload={"run_id": run.id}, status="DONE")
        database.session.add_all([own, foreign])
        database.session.flush()
        database.session.add(JobLog(job_id=foreign.id, event="FOREIGN_TRACE"))
        database.session.commit()
        for count in [199, 200, 201]:
            database.session.execute(delete(JobLog).where(JobLog.job_id == own.id))
            database.session.add_all([JobLog(job_id=own.id, event=f"OWN_PHASE_{index:03}") for index in range(count)])
            database.session.commit()
            for client, status in [(self.client, 401), (self.freelancer_client, 403), (self.admin_client, 200)]:
                with self.subTest(log_count=count, role_status=status):
                    before = database.session.query(JobLog).count()
                    response = client.get("/api/e2e-tests/runs/website-" + run.id)
                    self.assertEqual(response.status_code, status)
                    full = client.get(f"/api/e2e-tests/runs/website-{run.id}/report")
                    self.assertEqual(full.status_code, status)
                    if status == 200:
                        record = response.json["website"]
                        self.assertEqual(len(record["logs"]), min(count, 200))
                        self.assertEqual(record["logs_truncated"], count > 200)
                        self.assertEqual(record["logs"][0]["event"], f"OWN_PHASE_{max(0, count - 200):03}")
                        self.assertEqual(record["logs"][-1]["event"], f"OWN_PHASE_{count - 1:03}")
                        self.assertNotIn("FOREIGN_TRACE", [entry["event"] for entry in record["logs"]])
                        self.assertIsNone(record["cleanup_step"])
                        exported = full.get_json()
                        self.assertEqual(len(exported["execution_logs"]["items"]), count)
                        self.assertEqual(exported["execution_logs"]["count"], count)
                        self.assertTrue(exported["execution_logs"]["complete"])
                        self.assertEqual(exported["execution_logs"]["items"][0]["event"], "OWN_PHASE_000")
                        self.assertNotIn("FOREIGN_TRACE", [entry["event"] for entry in exported["execution_logs"]["items"]])
                        self.assertEqual(full.headers["Cache-Control"], "no-store")
                        self.assertIn(f"e2e-bericht-website-{run.id}.json", full.headers["Content-Disposition"])
                    self.assertEqual(database.session.query(JobLog).count(), before)
        own.kind = "BUILD"
        database.session.commit()
        self.assertEqual(self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json["website"]["logs"], [])
        self.assertEqual(self.admin_client.get(f"/api/e2e-tests/runs/website-{run.id}/report").json["execution_logs"]["count"], 0)
        own.kind, own.payload = "MOCK_RUN", {"run_id": run.id, "unexpected": True}
        database.session.commit()
        self.assertEqual(self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json["website"]["logs"], [])
        self.assertEqual(self.admin_client.get(f"/api/e2e-tests/runs/website-{run.id}/report").json["execution_logs"]["count"], 0)

    def test_actual_partial_report_download_closes_own_server_cursor_and_next_complete_download_still_works(self):
        run = self.website(402)
        own = Job(kind="MOCK_RUN", deduplication_key="mock-run:" + run.id, payload={"run_id": run.id}, status="DONE")
        database.session.add(own)
        database.session.flush()
        database.session.add_all([JobLog(job_id=own.id, event="OWN_FIRST"), JobLog(job_id=own.id, event="OWN_SECOND")])
        database.session.commit()
        cursors = []

        def observe_cursor(_connection, cursor, _statement, _parameters, context, _executemany):
            if context.execution_options.get("stream_results"):
                cursors.append(cursor)

        event.listen(database.engine, "after_cursor_execute", observe_cursor)
        response = None
        try:
            response = self.admin_client.get(f"/api/e2e-tests/runs/website-{run.id}/report", buffered=False)
            self.assertEqual(response.status_code, 200)
            chunks = iter(response.response)
            next(chunks)
            next(chunks)
            self.assertTrue(cursors)
        finally:
            if response is not None:
                response.close()
            event.remove(database.engine, "after_cursor_execute", observe_cursor)
        self.assertTrue(all(cursor.closed for cursor in cursors))
        complete = self.admin_client.get(f"/api/e2e-tests/runs/website-{run.id}/report").get_json()
        self.assertEqual(complete["execution_logs"]["count"], 2)
        self.assertEqual(database.session.query(JobLog).filter_by(job_id=own.id).count(), 2)

    def test_actual_full_lead_report_includes_only_own_e2e_trace_and_rejects_unit_or_invalid_identifier(self):
        lead, unit = self.lead(403), self.lead(404, suite="unit")
        database.session.add_all([JobLog(job_id=lead.id, event="LEAD_ONLY"), JobLog(job_id=unit.id, event="UNIT_FOREIGN")])
        database.session.commit()
        detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{lead.id}").json
        response = self.admin_client.get(detail["report_url"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual([entry["event"] for entry in response.get_json()["execution_logs"]["items"]], ["LEAD_ONLY"])
        for identifier in [f"lead-{unit.id}", "lead-0", "website-foreign", "lead-2147483648"]:
            with self.subTest(identifier=identifier):
                self.assertEqual(self.admin_client.get(f"/api/e2e-tests/runs/{identifier}/report").status_code, 404)

    def test_actual_report_snapshot_excludes_new_events_and_next_download_includes_them(self):
        run = self.website(405)
        own = Job(kind="MOCK_RUN", deduplication_key="mock-run:" + run.id, payload={"run_id": run.id}, status="DONE")
        database.session.add(own)
        database.session.flush()
        database.session.add_all([JobLog(job_id=own.id, event="OWN_FIRST"), JobLog(job_id=own.id, event="OWN_SECOND")])
        database.session.commit()
        response = self.admin_client.get(f"/api/e2e-tests/runs/website-{run.id}/report", buffered=False)
        try:
            with database.engine.begin() as connection:
                connection.execute(insert(JobLog).values(job_id=own.id, event="OWN_LATE"))
            exported = response.get_json()
        finally:
            response.close()
        self.assertEqual([entry["event"] for entry in exported["execution_logs"]["items"]], ["OWN_FIRST", "OWN_SECOND"])
        self.assertEqual(exported["execution_logs"]["count"], 2)
        next_report = self.admin_client.get(f"/api/e2e-tests/runs/website-{run.id}/report").get_json()
        self.assertEqual(next_report["execution_logs"]["count"], 3)
        self.assertEqual(next_report["execution_logs"]["items"][-1]["event"], "OWN_LATE")
