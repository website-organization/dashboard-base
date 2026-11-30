import logging
import threading
import uuid
from datetime import UTC, datetime

from sqlalchemy import insert, update

from app.database import database
from app.models.runtime_sessions import RuntimeSession

logger = logging.getLogger(__name__)


def start_runtime_tracking(application):
    stopped = threading.Event()
    lock = threading.Lock()
    identifier = uuid.uuid4().hex
    last = datetime.now(UTC)
    with application.app_context(), database.engine.begin() as connection:
        connection.execute(insert(RuntimeSession).values(id=identifier, started_at=last, heartbeat_at=last))
        engine = database.engine

    def heartbeat():
        nonlocal identifier, last
        while not stopped.wait(1):
            try:
                with lock:
                    if stopped.is_set():
                        return
                    now = datetime.now(UTC)
                    with engine.begin() as connection:
                        if (now - last).total_seconds() > 3:
                            connection.execute(update(RuntimeSession).where(RuntimeSession.id == identifier).values(stopped_at=last))
                            replacement = uuid.uuid4().hex
                            connection.execute(insert(RuntimeSession).values(id=replacement, started_at=now, heartbeat_at=now))
                        else:
                            replacement = identifier
                            connection.execute(update(RuntimeSession).where(RuntimeSession.id == identifier).values(heartbeat_at=now))
                    identifier, last = replacement, now
            except Exception:
                logger.exception("Betriebszeit konnte nicht gespeichert werden")

    def stop():
        stopped.set()
        with lock, engine.begin() as connection:
            now = datetime.now(UTC)
            ended = last if (now - last).total_seconds() > 3 else now
            connection.execute(update(RuntimeSession).where(RuntimeSession.id == identifier).values(heartbeat_at=ended, stopped_at=ended))

    threading.Thread(target=heartbeat, name="runtime-heartbeat", daemon=True).start()
    application.extensions["stop_runtime_tracking"] = stop
