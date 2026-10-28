import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from app.mail_errors import MailConfigurationError


class GmailCallback(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, format, *arguments):
        pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        valid_host = self.headers.get_all("Host", []) == ["127.0.0.1:" + str(self.server.server_port)]
        if len(self.path) > 8192 or parsed.path != "/oauth2/callback" or parsed.netloc or parsed.scheme or not valid_host:
            self.respond(404, "Unbekannter Anmeldeaufruf.")
            return
        query = parse_qs(parsed.query, keep_blank_values=True)
        state = query.get("state", [])
        if len(state) != 1 or not secrets.compare_digest(state[0].encode(), self.server.state.encode()):
            self.respond(400, "Anmeldezuordnung ist ungültig.")
            return
        code, error = query.get("code", []), query.get("error", [])
        if len(code) == 1 and code[0] and not error:
            self.server.authorization_code = code[0]
            self.respond(200, "Google-Anmeldung empfangen. Das Ergebnis erscheint im Terminal. Dieses Fenster kann geschlossen werden.")
        elif len(error) == 1 and not code:
            self.server.denied = True
            self.respond(400, "Google-Anmeldung wurde nicht freigegeben.")
        else:
            self.respond(400, "Unvollständige Anmeldeantwort.")

    def respond(self, status, message):
        content = message.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)


def callback_server():
    server = HTTPServer(("127.0.0.1", 0), GmailCallback)
    server.timeout = 1
    server.state, server.authorization_code, server.denied = secrets.token_urlsafe(32), None, False
    return server


def await_code(server, timeout=900):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not server.authorization_code and not server.denied:
        server.handle_request()
    if not server.authorization_code:
        raise MailConfigurationError("Google-Anmeldung abgelehnt oder nach 15 Minuten abgelaufen")
    return server.authorization_code
