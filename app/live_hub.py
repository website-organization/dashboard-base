import asyncio
import json
import logging
import secrets
from contextlib import suppress

import psycopg
from sqlalchemy import text

from app.database import database

logger = logging.getLogger(__name__)


class LiveHub:
    def __init__(self, application):
        self.application = application
        with application.app_context():
            self.arguments, self.options = database.engine.dialect.create_connect_args(database.engine.url)
            self.options.update(application.config.get("SQLALCHEMY_ENGINE_OPTIONS", {}).get("connect_args", {}))
            self.schema = database.session.scalar(text("SELECT current_schema()"))
        self.listeners = {}
        self.ready = asyncio.Event()
        self.identifier = secrets.token_hex(12)
        self.task = None

    def subscribe(self, identity):
        queue = asyncio.Queue(maxsize=1)
        self.listeners[queue] = identity
        return queue

    def publish(self, notification):
        if not isinstance(notification, dict):
            return
        if notification.get("schema") != self.schema:
            return
        table, audiences = notification.get("table"), notification.get("audiences")
        if not isinstance(table, str) or not isinstance(audiences, list) or not all(isinstance(value, str) for value in audiences):
            return
        event = {"revision": secrets.token_hex(16), "tables": [table]}
        for queue, identity in tuple(self.listeners.items()):
            if identity not in audiences and "everyone" not in audiences:
                continue
            value = event
            if queue.full():
                queue.get_nowait()
                value = {**event, "tables": ["*"]}
            queue.put_nowait(value)

    async def listen(self):
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(*self.arguments, **self.options, autocommit=True) as connection:
                    await connection.execute("LISTEN dashboard_changes")
                    self.ready.set()
                    for queue in self.listeners:
                        if queue.full():
                            queue.get_nowait()
                        queue.put_nowait({"revision": self.identifier, "tables": ["*"]})
                    async for notification in connection.notifies():
                        self.publish(json.loads(notification.payload))
            except (psycopg.Error, OSError, ValueError, KeyError):
                self.ready.clear()
                logger.warning("Ereignisverbindung unterbrochen; erneuter Abgleich erforderlich")
                await asyncio.sleep(1)

    async def start(self):
        self.task = asyncio.create_task(self.listen())
        try:
            await asyncio.wait_for(self.ready.wait(), timeout=5)
        except TimeoutError:
            logger.warning("Ereignisverbindung noch nicht verfügbar")

    async def stop(self):
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
