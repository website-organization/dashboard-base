from alembic import context
from sqlalchemy import text

from app import create_app
from app.database import database
from app.models import __all__

if not __all__:
    raise RuntimeError("Modelle fehlen")
application = create_app()
with application.app_context(), database.engine.connect() as connection:
    context.configure(connection=connection, target_metadata=database.metadata)
    with context.begin_transaction():
        connection.execute(text("SELECT pg_advisory_xact_lock(84751003)"))
        context.run_migrations()
