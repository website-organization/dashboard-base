from threading import BoundedSemaphore

from flask import Response, abort, g

from app.database import database
from app.mobile_browser import MOBILE_PREVIEW_LIMIT

stream_slots = BoundedSemaphore(MOBILE_PREVIEW_LIMIT)


def http_frames(browser):
    if not stream_slots.acquire(blocking=False):
        abort(429, "Alle acht mobilen Bildverbindungen sind belegt.")
    response = Response(browser.stream(), content_type="multipart/x-mixed-replace; boundary=frame")
    response.call_on_close(stream_slots.release)
    return response


def socket_frames(socket, **_):
    database.session.remove()
    if not stream_slots.acquire(blocking=False):
        socket.close(reason=1013, message="Alle acht mobilen Bildverbindungen sind belegt.")
        return
    try:
        for image in g.frame_browser.images():
            if not socket.connected:
                break
            socket.send(image)
    finally:
        stream_slots.release()
