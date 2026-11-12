import os
from datetime import UTC, datetime, timedelta

from app.database import database
from app.demo_schedule import schedule_demo_windows
from app.website_publication import PublicationUnavailable
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualDemoWindowCases(IntegrationCase):
    def test_actual_publication_marker_and_legacy_release_start_only_one_immutable_demo_window(self):
        selected = ready_preview(self)
        customer = selected.customer
        customer.demo_first_published_at = customer.demo_expires_at = None
        database.session.commit()
        oldest = datetime(2026, 11, 1, tzinfo=UTC)
        os.utime(selected.release, (oldest.timestamp(), oldest.timestamp()))
        with self.subTest(actual_legacy_release_controls_first_window=True):
            self.assertEqual(schedule_demo_windows(), 1)
            self.assertEqual(customer.demo_first_published_at, oldest)
            self.assertEqual(customer.demo_expires_at, oldest + timedelta(days=14))
        marker = selected.root / customer.slug / ".first-published-at"
        marker.write_text(datetime.now(UTC).isoformat())
        with self.subTest(later_marker_cannot_extend_existing_window=True):
            self.assertEqual(schedule_demo_windows(), 0)
            self.assertEqual(customer.demo_first_published_at, oldest)
            self.assertEqual(customer.demo_expires_at, oldest + timedelta(days=14))
        customer.demo_first_published_at = customer.demo_expires_at = None
        database.session.commit()
        marker.write_text("Own corrupt publication date")
        with self.subTest(corrupt_marker_cannot_grant_fresh_window=True), self.assertRaises(PublicationUnavailable):
            schedule_demo_windows()
        database.session.rollback()
        self.assertIsNone(customer.demo_first_published_at)
        self.assertIsNone(customer.demo_expires_at)
