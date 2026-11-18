from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from app.database import database
from app.models import Customer, WebsiteImageQuality
from integration.fixtures import approved_customer
from integration.support import IntegrationCase
from migrations.versions import image_quality_43


class ActualImageQualityMigrationCases(IntegrationCase):
    def test_image_quality_migration_preserves_existing_customers_and_matches_model(self):
        customer = approved_customer(1)
        identifier = customer.id
        database.session.commit()
        with database.engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            WebsiteImageQuality.__table__.drop(connection)
            with Operations.context(MigrationContext.configure(connection)):
                image_quality_43.upgrade()
            inspector = inspect(connection)
            self.assertEqual(
                {column["name"] for column in inspector.get_columns("website_image_quality")}, set(WebsiteImageQuality.__table__.columns.keys())
            )
            self.assertEqual(
                set(inspector.get_pk_constraint("website_image_quality")["constrained_columns"]), {"customer_id", "source_sha256", "policy"}
            )
            self.assertEqual(inspector.get_foreign_keys("website_image_quality")[0]["options"]["ondelete"], "CASCADE")
        database.session.add(
            WebsiteImageQuality(customer_id=identifier, source_sha256="a" * 64, policy=1, assessment={"decision": "KEEP", "kind": "PHOTO"})
        )
        database.session.commit()
        self.assertIsNotNone(database.session.get(Customer, identifier))
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 1)
        database.session.commit()
        with database.engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            with Operations.context(MigrationContext.configure(connection)):
                image_quality_43.downgrade()
            self.assertNotIn("website_image_quality", inspect(connection).get_table_names())
        self.assertIsNotNone(database.session.get(Customer, identifier))
