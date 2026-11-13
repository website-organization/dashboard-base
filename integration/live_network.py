import asyncio
import json
import socket
import time

import uvicorn

from app.database import database
from app.live_files import LiveFiles
from app.live_hub import LiveHub
from app.live_server import LiveApplication
from app.models import User
from integration.fixtures import approved_customer
from integration.support import IntegrationCase
from migrations.live_events_sql import install_notifications


class LiveNetworkTests(IntegrationCase):
    def setUp(self):
        super().setUp()
        with database.engine.begin() as connection:
            install_notifications(connection)

    def test_real_http_stream_commit_notification_and_revoked_session(self):
        admin = User(username="network-admin", role="ADMIN")
        database.session.add(admin)
        database.session.commit()
        with self.client.session_transaction() as session:
            session["user_id"] = admin.id
        cookie = self.client.get_cookie("session").value

        async def exercise():
            application = LiveApplication(self.application)
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
            listener.setblocking(False)
            port = listener.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(application, log_level="error", access_log=False, timeout_graceful_shutdown=1))
            task = asyncio.create_task(server.serve(sockets=[listener]))
            writer = None
            try:
                async with asyncio.timeout(5):
                    while not server.started:
                        if task.done():
                            await task
                        await asyncio.sleep(0.01)
                reader, writer = await asyncio.open_connection("127.0.0.1", port)
                writer.write(f"GET /api/live HTTP/1.1\r\nHost: localhost\r\nCookie: session={cookie}\r\n\r\n".encode())
                await writer.drain()
                headers = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=3)
                self.assertIn(b"200 OK", headers)
                self.assertIn(b"text/event-stream", headers)
                self.assertIn(b"x-accel-buffering: no", headers)
                initial = await asyncio.wait_for(reader.readuntil(b"\n\n"), timeout=3)
                self.assertIn(b'"tables":["*"]', initial)
                started = time.monotonic()
                admin.username = "updated-over-network"
                database.session.commit()
                changed = await asyncio.wait_for(reader.readuntil(b"\n\n"), timeout=3)
                self.assertIn(b'"tables":["users"]', changed)
                print(json.dumps({"sse_commit_to_socket_ms": round((time.monotonic() - started) * 1000, 2)}), flush=True)
                admin.role = "DISABLED"
                database.session.commit()
                ended = await asyncio.wait_for(reader.readuntil(b"\n\n"), timeout=3)
                self.assertIn(b"event: session-ended", ended)
                self.assertNotIn(b"DISABLED", ended)
            finally:
                if writer:
                    writer.close()
                    await writer.wait_closed()
                server.should_exit = True
                await asyncio.wait_for(task, timeout=5)
                listener.close()
            self.assertFalse(application.hub.listeners)
            self.assertTrue(application.hub.task.done())
            self.assertTrue(application.files.task.done())

        asyncio.run(exercise())

    def test_external_publication_pointer_update_notifies_only_its_customer(self):
        customer = approved_customer(1)
        root = self.directory / "previews"
        site = root / customer.slug
        site.mkdir(parents=True)
        self.application.config["WEBSITE_STORAGE_DIRECTORY"] = str(root)

        async def exercise():
            hub = LiveHub(self.application)
            own = hub.subscribe("customer:" + customer.id)
            other = hub.subscribe("customer:other")
            admin = hub.subscribe("admin")
            files = LiveFiles(hub)
            await files.sample()
            self.assertTrue(own.empty())
            current = site / "current"
            current.symlink_to("releases/own-test-version")
            await files.sample()
            self.assertEqual(own.get_nowait()["tables"], ["publications"])
            self.assertEqual(admin.get_nowait()["tables"], ["publications"])
            self.assertTrue(other.empty())
            await files.sample()
            self.assertTrue(own.empty())
            current.unlink()
            await files.sample()
            self.assertEqual(own.get_nowait()["tables"], ["publications"])

        asyncio.run(exercise())
