import mimetypes
import os
import re
import shutil
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from app import create_app
from app.local_preview_configuration import local_preview_enabled
from app.local_preview_proxy import forward_preview_response, preview_backend
from app.website_project_proxy import deliver_live_project
from app.website_publication import publication_root, published_website
from app.working_preview import working_publication


class LocalPreviewHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *arguments):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def do_GET(self):
        self.respond()

    def do_HEAD(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def respond(self):
        match = re.fullmatch(r"([a-z0-9]+(?:-[a-z0-9]+)*)\.preview\.localhost:(5080|5443)", self.headers.get("Host", ""))
        if not match or int(match[2]) != self.server.server_port:
            self.send_error(403)
            return
        slug = match[1]
        try:
            if self.server.server_port == 5080:
                self.send_response(308)
                self.send_header("Location", "https://" + slug + ".preview.localhost:5443" + self.path)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            path = urlsplit(self.path)
            proxy = {"/__preview/login": "/preview/login", "/__preview/enter": "/preview/enter"}
            if path.path in proxy:
                destination = proxy[path.path] + ("?" + path.query if path.query else "")
                forward_preview_response(self, preview_backend(self, slug, destination))
                return
            if self.command not in {"GET", "HEAD"}:
                self.send_error(405)
                return
            authorization = preview_backend(self, slug, "/api/website/authorize")
            if authorization[0] != 204:
                if authorization[0] == 401:
                    authorization = preview_backend(self, slug, "/preview/login")
                forward_preview_response(self, authorization)
                return
            with self.server.application.app_context():
                self.deliver(slug, {name.lower(): value for name, value in authorization[1]}.get("x-website-release"))
        except (OSError, ValueError, KeyError):
            self.send_error(503)

    def deliver(self, slug, authorized):
        working = working_publication(slug)
        if working and working.get("mode") == "LIVE" and authorized == "working":
            deliver_live_project(self, slug)
            return
        if working and working.get("mode") == "LIVE":
            working = None
        working_release = f"{working['sequence']:012d}-{working['commit']}" if working else None
        publication = working if working and authorized == working_release else published_website(slug)
        if not publication:
            self.send_error(404)
            return
        release = f"{publication['sequence']:012d}-{publication['commit']}"
        if authorized != release:
            self.send_error(503)
            return
        parts = unquote(urlsplit(self.path).path).strip("/").split("/")
        if parts[0] == "_releases":
            if len(parts) < 3 or parts[1] != release:
                self.send_error(403)
                return
            parts = parts[2:]
        if any(part in {".", ".."} or part.startswith(".") or "\\" in part for part in parts):
            self.send_error(403)
            return
        root = publication_root() / slug / "releases" / release
        target = root
        for part in parts:
            target = target / part
            if target.is_symlink():
                self.send_error(403)
                return
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file() or target.is_symlink() or not target.resolve().is_relative_to(root):
            self.send_error(404)
            return
        with target.open("rb") as content:
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(os.fstat(content.fileno()).st_size))
            self.send_header("X-Website-Release", release)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                shutil.copyfileobj(content, self.wfile)


def serve_local_previews():
    application = create_app()
    with application.app_context():
        if not local_preview_enabled():
            raise ValueError("Lokaler Vorschau-Modus ist nicht aktiviert")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(os.environ["LOCAL_PREVIEW_CERTIFICATE"], os.environ["LOCAL_PREVIEW_PRIVATE_KEY"])
    servers = [ThreadingHTTPServer(("127.0.0.1", port), LocalPreviewHandler) for port in [5080, 5443]]
    servers[1].socket = context.wrap_socket(servers[1].socket, server_side=True)
    for server in servers:
        server.application = application
    redirect = threading.Thread(target=servers[0].serve_forever, daemon=True)
    redirect.start()
    try:
        servers[1].serve_forever()
    finally:
        for server in servers:
            server.server_close()


if __name__ == "__main__":
    serve_local_previews()
