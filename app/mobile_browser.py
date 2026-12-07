import base64
import json
import os
import secrets
import subprocess
import threading
import time
from contextlib import suppress

from flask import abort

from app.mobile_network import MobileProxy

MOBILE_PREVIEW_LIMIT = 8


class MobileBrowser:
    def __init__(self, url, preview):
        self.generation = secrets.token_hex(16)
        self.activity = self.lease = time.monotonic()
        self.updated = threading.Condition()
        self.writer = threading.Lock()
        self.frame = None
        self.closed = False
        self.proxy = MobileProxy(preview)
        environment = {key: os.environ[key] for key in ("PATH", "LANG", "PLAYWRIGHT_BROWSERS_PATH") if key in os.environ}
        try:
            self.process = subprocess.Popen(
                ["node", "/application/browser/mobile-session.js"],
                env={**environment, "HOME": "/tmp"},
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            self.send(
                {"url": url, "proxy": self.proxy.server_address[1], "certificate": os.environ.get("LOCAL_PREVIEW_CERTIFICATE") if preview else None}
            )
        except (OSError, ValueError):
            self.proxy.shutdown()
            self.proxy.server_close()
            raise
        threading.Thread(target=self.read_frames, daemon=True).start()
        threading.Thread(target=self.expire, daemon=True).start()

    def send(self, value):
        with self.writer:
            self.process.stdin.write(json.dumps(value).encode() + b"\n")
            self.process.stdin.flush()

    def read_frames(self):
        try:
            with self.process.stdout as frames:
                for line in frames:
                    frame = base64.b64decode(line, validate=False)
                    with self.updated:
                        self.frame = frame
                        self.updated.notify_all()
        finally:
            self.close()

    def close(self):
        with self.updated:
            if self.closed:
                return
            self.closed = True
            self.updated.notify_all()
        with self.writer, suppress(OSError):
            self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.proxy.shutdown()
        self.proxy.server_close()

    def expire(self):
        while not self.closed:
            if time.monotonic() > min(self.lease + 30, self.activity + 600):
                self.close()
                return
            time.sleep(2)

    def images(self):
        previous = None
        while True:
            with self.updated:
                self.updated.wait_for(lambda previous=previous: self.closed or self.frame is not previous, timeout=5)
                if self.closed:
                    return
                previous = self.frame
            if previous:
                yield previous

    def stream(self):
        part = b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        yield part
        for image in self.images():
            yield image + b"\r\n" + part


sessions = {}
allocation = threading.Lock()


def active_mobile_grants():
    with allocation:
        return {browser.grant for browser in sessions.values() if not browser.closed and browser.grant}


def start_browser(owner, destination, preview, grant=None, generation=None):
    with allocation:
        for expired in [key for key, browser in sessions.items() if browser.closed]:
            del sessions[expired]
        if owner not in sessions:
            if len(sessions) >= MOBILE_PREVIEW_LIMIT:
                abort(429, "Alle acht mobilen Vorschauen sind belegt.")
            browser = MobileBrowser(destination(), preview)
            browser.grant = grant
            sessions[owner] = browser
        browser = sessions[owner]
        if generation is not None:
            browser.generation = generation
        browser.lease = time.monotonic()
        return browser.generation


def current_browser(owner, generation, *, release=False):
    with allocation:
        browser = sessions.get(owner)
        if not browser or browser.closed or generation != browser.generation:
            abort(410, "Die mobile Browsersitzung wurde beendet.")
        if release:
            del sessions[owner]
        return browser


def valid_input(event):
    if not isinstance(event, dict):
        return False
    kind = event.get("type")
    if kind in ("up", "back"):
        return True
    if kind == "text":
        return isinstance(event.get("key"), str) and len(event["key"]) <= 2048
    if kind == "key":
        return event.get("key") in ("Enter", "Backspace", "Delete", "Tab", "Escape", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End")
    fields = ("x", "y", "delta") if kind == "wheel" else ("x", "y")
    return kind in ("down", "move", "wheel") and all(type(event.get(k)) in (int, float) and abs(event[k]) <= 10000 for k in fields)
