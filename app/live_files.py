import asyncio
import re
from contextlib import suppress
from pathlib import Path

from sqlalchemy import select

from app.database import database
from app.hosting_paths import metrics_location
from app.models import Customer, HostingServer


def file_signature(path):
    try:
        value = path.lstat()
        return value.st_ino, value.st_mtime_ns, value.st_size
    except OSError:
        return None


def file_snapshots(application, schema):
    result = {}
    with application.app_context():
        roots = [application.config.get(name) for name in ("WEBSITE_STORAGE_DIRECTORY", "WEBSITE_PRODUCTION_STORAGE_DIRECTORY")]
        if any(roots):
            for customer in database.session.scalars(select(Customer)):
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", customer.slug) or len(customer.slug) > 80:
                    continue
                for root in roots:
                    if not root:
                        continue
                    path = Path(root) / customer.slug / "current"
                    notice = {"schema": schema, "table": "publications", "audiences": ["admin", "customer:" + customer.id]}
                    result[str(path)] = file_signature(path), notice
        for server in database.session.scalars(select(HostingServer)):
            try:
                path, _ = metrics_location(server)
            except ValueError:
                continue
            result[str(path)] = file_signature(path), {"schema": schema, "table": "hosting_metrics", "audiences": ["admin"]}
    return result


class LiveFiles:
    def __init__(self, hub):
        self.hub = hub
        self.previous = None
        self.task = None

    async def sample(self):
        current = await asyncio.to_thread(file_snapshots, self.hub.application, self.hub.schema)
        if self.previous is not None:
            for name in current.keys() | self.previous.keys():
                before, after = self.previous.get(name), current.get(name)
                if before != after:
                    self.hub.publish((after or before)[1])
        self.previous = current

    async def watch(self):
        while True:
            try:
                await self.sample()
            except Exception:
                self.hub.application.logger.warning("Dateistand für Live-Anzeigen konnte nicht abgeglichen werden")
            await asyncio.sleep(1)

    async def start(self):
        self.task = asyncio.create_task(self.watch())

    async def stop(self):
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
