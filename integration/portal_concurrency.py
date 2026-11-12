import hashlib
from io import BytesIO

from sqlalchemy import text

from app.database import database
from app.demo_access import preview_identity
from app.models import Customer, Job, PortalRequest, PortalUpload, UpdateRequest
from app.portal_updates import authorized_portal_update
from integration.concurrent_requests import simultaneous_requests
from integration.fixtures import approved_customer
from integration.portal_updates import image_content
from integration.support import IntegrationCase


class ActualPortalConcurrencyCases(IntegrationCase):
    def submission(self, customer, key, prompt):
        identifier, identity = customer.id, preview_identity(customer)
        content = image_content()

        def submit():
            with self.application.test_client() as client:
                with client.session_transaction() as session:
                    session.update(portal_customer={"id": identifier, "identity": identity}, portal_csrf="own-concurrent-csrf")
                return client.post(
                    "/portal/updates",
                    data={
                        "csrf_token": "own-concurrent-csrf",
                        "prompt": prompt,
                        "request_key": key,
                        "attachments": (BytesIO(content), "own.png", "image/png"),
                    },
                )

        return submit

    def assert_single_complete_order(self, customer, prompt):
        record = database.session.query(PortalRequest).filter_by(customer_id=customer.id).one()
        update = database.session.get(UpdateRequest, record.update_request_id)
        upload = database.session.query(PortalUpload).filter_by(request_id=record.id).one()
        job = database.session.query(Job).filter_by(deduplication_key="portal-update:" + str(update.id)).one()
        self.assertEqual((record.prompt, update.content, update.status), (prompt, prompt, "PENDING"))
        self.assertEqual((job.kind, job.payload), ("UPDATE", {"update_request_id": update.id}))
        self.assertEqual((upload.content, upload.sha256), (image_content(), hashlib.sha256(image_content()).hexdigest()))
        self.assertEqual(authorized_portal_update(update).id, record.id)
        return record.id

    def test_parallel_identical_requests_share_one_complete_order_and_job(self):
        customer = approved_customer(1)
        identifier = customer.id
        operation = self.submission(customer, "a" * 32, "Own concurrent change")
        responses = simultaneous_requests(self, "customers", [operation, operation])
        self.assertEqual([response.status_code for response in responses], [202, 202])
        record_id = self.assert_single_complete_order(database.session.get(Customer, identifier), "Own concurrent change")
        self.assertEqual([response.json["id"] for response in responses], [record_id, record_id])
        for model in [PortalRequest, PortalUpload, UpdateRequest, Job]:
            self.assertEqual(database.session.query(model).count(), 1)

    def test_parallel_different_requests_accept_one_and_reject_the_other_without_partial_rows(self):
        customer = approved_customer(1)
        identifier = customer.id
        prompts = ["Own first change", "Own second change"]
        operations = [self.submission(customer, key * 32, prompt) for key, prompt in zip(["a", "b"], prompts, strict=True)]
        responses = simultaneous_requests(self, "customers", operations)
        self.assertEqual(sorted(response.status_code for response in responses), [202, 409])
        winner = next(index for index, response in enumerate(responses) if response.status_code == 202)
        record_id = self.assert_single_complete_order(database.session.get(Customer, identifier), prompts[winner])
        self.assertEqual(responses[winner].json["id"], record_id)
        for model in [PortalRequest, PortalUpload, UpdateRequest, Job]:
            self.assertEqual(database.session.query(model).count(), 1)

    def test_database_job_failure_rolls_back_order_and_upload_then_same_request_can_retry(self):
        customer = approved_customer(1)
        identifier = customer.id
        submit = self.submission(customer, "a" * 32, "Own retry after transaction failure")
        with database.engine.begin() as connection:
            connection.execute(
                text("CREATE FUNCTION own_reject_job() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'own job failure'; END $$")
            )
            connection.execute(text("CREATE TRIGGER own_reject_job BEFORE INSERT ON jobs FOR EACH ROW EXECUTE FUNCTION own_reject_job()"))
        database.session.remove()
        try:
            response = submit()
            self.assertEqual((response.status_code, response.json), (500, {"code": 500, "message": "Interner Fehler"}))
            database.session.remove()
            for model in [PortalRequest, PortalUpload, UpdateRequest, Job]:
                self.assertEqual(database.session.query(model).count(), 0)
        finally:
            database.session.remove()
            with database.engine.begin() as connection:
                connection.execute(text("DROP TRIGGER own_reject_job ON jobs"))
                connection.execute(text("DROP FUNCTION own_reject_job()"))
        response = submit()
        self.assertEqual(response.status_code, 202)
        self.assertEqual(
            self.assert_single_complete_order(database.session.get(Customer, identifier), "Own retry after transaction failure"), response.json["id"]
        )
