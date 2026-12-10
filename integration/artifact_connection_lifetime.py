from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.build_artifact_files import artifact_directory
from app.database import database
from app.models import WebsiteBuild
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class ArtifactConnectionLifetimeCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        with self.application.app_context():
            approved_customer(1)
            self.build_id = database.session.query(WebsiteBuild.id).scalar()

    def test_parallel_path_lookups_release_connections_before_file_work(self):
        barrier = Barrier(32, timeout=10)

        def lookup(_):
            with self.application.app_context():
                path = artifact_directory(self.build_id)
                retained = database.session().in_transaction()
                barrier.wait()
                return path, retained

        with ThreadPoolExecutor(max_workers=32) as executor:
            results = list(executor.map(lookup, range(32)))
        self.assertEqual(len({path for path, _ in results}), 1)
        self.assertTrue(all(not retained for _, retained in results))

    def test_path_lookup_preserves_existing_caller_transaction(self):
        with self.application.app_context():
            build = database.session.get(WebsiteBuild, self.build_id)
            before = build.status
            build.status = "SOURCE_CAPTURE"
            transaction = database.session().get_transaction()
            artifact_directory(self.build_id)
            self.assertIs(database.session().get_transaction(), transaction)
            database.session.rollback()
            self.assertEqual(database.session.get(WebsiteBuild, self.build_id).status, before)
