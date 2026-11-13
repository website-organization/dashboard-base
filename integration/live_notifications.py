import asyncio
import json

from sqlalchemy import inspect, select, text

from app.database import database
from app.live_hub import LiveHub
from app.models import Customer, LeadAssignment, Target, User
from integration.support import IntegrationCase
from migrations.live_events_sql import install_notifications, remove_notifications


class LiveNotificationTests(IntegrationCase):
    def setUp(self):
        super().setUp()
        with database.engine.begin() as connection:
            install_notifications(connection)
        self.users = [User(username=name, role="FREELANCER") for name in ("first", "second")]
        self.target = Target(url="https://example.invalid", contact_person="Test", email="test@example.invalid", phone_number="")
        database.session.add_all([*self.users, self.target])
        database.session.flush()
        self.customer = Customer(id="live0001", target_id=self.target.id, slug="live-test", access_code="23456789AB")
        database.session.add(self.customer)
        database.session.add(LeadAssignment(target_id=self.target.id, freelancer_id=self.users[0].id))
        database.session.commit()

    def run_events(self, callback):
        async def exercise():
            hub = LiveHub(self.application)
            await hub.start()
            self.assertTrue(hub.ready.is_set())
            queues = {name: hub.subscribe(name) for name in ("admin", "customer:live0001", "customer:other", "freelancer:1", "freelancer:2")}
            try:
                await callback(queues)
            finally:
                await hub.stop()

        asyncio.run(exercise())

    def test_notification_is_after_commit_and_scoped_to_owners(self):
        async def exercise(queues):
            self.target.contact_person = "Changed"
            database.session.flush()
            await asyncio.sleep(0.05)
            self.assertTrue(all(queue.empty() for queue in queues.values()))
            database.session.commit()
            for name in ("admin", "customer:live0001", "freelancer:1"):
                event = await asyncio.wait_for(queues[name].get(), timeout=2)
                self.assertEqual(event["tables"], ["targets"])
                self.assertNotIn("Changed", json.dumps(event))
            self.assertTrue(queues["customer:other"].empty())
            self.assertTrue(queues["freelancer:2"].empty())

        self.run_events(exercise)

    def test_rollback_produces_no_notification(self):
        async def exercise(queues):
            self.target.contact_person = "Rolled back"
            database.session.flush()
            database.session.rollback()
            await asyncio.sleep(0.1)
            self.assertTrue(all(queue.empty() for queue in queues.values()))

        self.run_events(exercise)

    def test_assignment_move_notifies_old_and_new_freelancer(self):
        async def exercise(queues):
            assignment = database.session.scalar(select(LeadAssignment))
            assignment.freelancer_id = self.users[1].id
            database.session.commit()
            for name in ("admin", "customer:live0001", "freelancer:1", "freelancer:2"):
                event = await asyncio.wait_for(queues[name].get(), timeout=2)
                self.assertTrue(set(event["tables"]).intersection({"lead_assignments", "*"}))

        self.run_events(exercise)

    def test_all_business_tables_have_trigger_and_downgrade_removes_it(self):
        with database.engine.begin() as connection:
            tables = set(inspect(connection).get_table_names()) - {"audit_logs", "portal_login_limits"}
            actual = (
                connection.execute(text("SELECT event_object_table FROM information_schema.triggers WHERE trigger_schema=current_schema()"))
                .scalars()
                .all()
            )
            self.assertEqual(set(actual), tables)
            remove_notifications(connection)
            self.assertEqual(connection.scalar(text("SELECT count(*) FROM information_schema.triggers WHERE trigger_schema=current_schema()")), 0)

    def test_bounded_queue_coalesces_and_other_schema_is_ignored(self):
        async def exercise(queues):
            hub = LiveHub(self.application)
            queue = hub.subscribe("admin")
            event = {"schema": hub.schema, "table": "jobs", "audiences": ["admin"]}
            hub.publish({**event, "schema": "different"})
            self.assertTrue(queue.empty())
            for invalid in [None, [], 1, {**event, "table": []}, {**event, "audiences": None}, {**event, "audiences": [1]}]:
                hub.publish(invalid)
            self.assertTrue(queue.empty())
            hub.publish(event)
            hub.publish({**event, "table": "targets"})
            self.assertEqual(queue.qsize(), 1)
            self.assertEqual(queue.get_nowait()["tables"], ["*"])

        self.run_events(exercise)
