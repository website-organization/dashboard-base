import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import create_app
from app.local_preview_proxy import preview_backend
from app.website_project_proxy import deliver_live_project


class WebsiteProjectHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *arguments):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def do_GET(self):
        self.deliver()

    def do_HEAD(self):
        self.deliver()

    def deliver(self):
        host = self.headers.get("Host", "")
        match = re.fullmatch(r"vorschau\.([a-z0-9]+(?:-[a-z0-9]+)*)\.bievjucs-websites\.de", host)
        if not match:
            self.send_error(403)
            return
        slug = match[1]
        try:
            authorization = preview_backend(self, slug, "/api/website/authorize")
            headers = {name.lower(): value for name, value in authorization[1]}
            if authorization[0] != 204:
                self.send_error(authorization[0])
                return
            if headers.get("x-website-release") != "working":
                self.send_error(404)
                return
            with self.server.application.app_context():
                deliver_live_project(self, slug)
        except (OSError, ValueError, KeyError):
            self.send_error(503)


def serve_project_previews():
    server = ThreadingHTTPServer(("0.0.0.0", 5002), WebsiteProjectHandler)
    server.application = create_app()
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    serve_project_previews()
