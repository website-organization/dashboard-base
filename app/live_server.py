import asyncio
import json
import re
from contextlib import suppress
from urllib.parse import parse_qs

from app import create_app
from app.live_access import live_identity
from app.live_files import LiveFiles
from app.live_hub import LiveHub


class LiveApplication:
    def __init__(self, application):
        self.application = application
        self.hub = LiveHub(application)
        self.files = LiveFiles(self.hub)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            await self.lifecycle(receive, send)
            return
        if scope["type"] != "http":
            return
        if scope["path"] == "/health":
            await self.response(send, 200 if self.hub.ready.is_set() else 503)
            return
        if scope["path"] != "/api/live" or scope["method"] != "GET":
            await self.response(send, 404)
            return
        headers = {key.decode("latin1"): value.decode("latin1") for key, value in scope["headers"]}
        if headers.get("sec-fetch-site") == "cross-site":
            await self.response(send, 403)
            return
        parameters = parse_qs(scope.get("query_string", b"").decode("utf-8", errors="replace"), keep_blank_values=True)
        if set(parameters) - {"customer"} or parameters.get("customer") is not None and len(parameters["customer"]) != 1:
            await self.response(send, 400)
            return
        customer_id = parameters.get("customer", [None])[0]
        if customer_id is not None and re.fullmatch(r"[A-Za-z0-9_-]{1,8}", customer_id) is None:
            await self.response(send, 400)
            return
        identity = await asyncio.to_thread(live_identity, self.application, headers, customer_id)
        if not identity:
            await self.response(send, 401)
            return
        if not self.hub.ready.is_set() or len(self.hub.listeners) >= 512:
            await self.response(send, 503)
            return
        await self.stream(identity, headers, customer_id, receive, send)

    async def response(self, send, status):
        await send({"type": "http.response.start", "status": status, "headers": [(b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": b""})

    async def stream(self, identity, headers, customer_id, receive, send):
        queue = self.hub.subscribe(identity)
        disconnected = asyncio.create_task(self.disconnected(receive))
        pending = None
        try:
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [
                        (b"content-type", b"text/event-stream"),
                        (b"cache-control", b"no-store"),
                        (b"x-accel-buffering", b"no"),
                        (b"x-content-type-options", b"nosniff"),
                    ],
                }
            )
            await self.event(send, {"revision": self.hub.identifier, "tables": ["*"]})
            while not disconnected.done():
                pending = asyncio.create_task(queue.get())
                ready, _ = await asyncio.wait([pending, disconnected], timeout=15, return_when=asyncio.FIRST_COMPLETED)
                if disconnected in ready:
                    return
                authorized = await asyncio.to_thread(live_identity, self.application, headers, customer_id)
                if authorized != identity:
                    await send({"type": "http.response.body", "body": b"event: session-ended\ndata: {}\n\n", "more_body": True})
                    return
                if not self.hub.ready.is_set():
                    return
                if pending in ready:
                    await self.event(send, pending.result())
                else:
                    pending.cancel()
                    with suppress(asyncio.CancelledError):
                        await pending
                    await asyncio.wait_for(
                        send({"type": "http.response.body", "body": b"event: heartbeat\ndata: {}\n\n", "more_body": True}), timeout=10
                    )
        finally:
            self.hub.listeners.pop(queue, None)
            for task in (pending, disconnected):
                if task:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
            await send({"type": "http.response.body", "body": b""})

    async def event(self, send, value):
        body = "event: change\nid: " + value["revision"] + "\ndata: " + json.dumps(value, separators=(",", ":")) + "\n\n"
        await asyncio.wait_for(send({"type": "http.response.body", "body": body.encode(), "more_body": True}), timeout=10)

    async def disconnected(self, receive):
        while (await receive())["type"] != "http.disconnect":
            pass

    async def lifecycle(self, receive, send):
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await self.hub.start()
                await self.files.start()
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await self.files.stop()
                await self.hub.stop()
                await send({"type": "lifespan.shutdown.complete"})
                return


def create_live_app():
    return LiveApplication(create_app())
