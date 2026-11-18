from importlib import import_module

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect

from app.database import database
from app.models import WebsiteFormBackend, WebsiteFormMessage
from integration.support import IntegrationCase


class WebsiteFormSchemaCases(IntegrationCase):
    def test_additive_migration_matches_models_and_downgrade_only_removes_its_tables(self):
        for model in [WebsiteFormMessage, WebsiteFormBackend]:
            model.__table__.drop(database.engine)
        migration = import_module("migrations.versions.website_forms_41")
        with database.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            inspector = inspect(connection)
            for model in [WebsiteFormBackend, WebsiteFormMessage]:
                actual = {column["name"]: column["nullable"] for column in inspector.get_columns(model.__tablename__)}
                self.assertEqual(actual, {column.name: column.nullable for column in model.__table__.columns})
            migration.downgrade()
            tables = inspect(connection).get_table_names()
            self.assertNotIn("website_form_backends", tables)
            self.assertNotIn("website_form_messages", tables)
            self.assertIn("customers", tables)
