import select
import socket
import socketserver
import threading
from urllib.parse import urlsplit

from app.local_preview_configuration import local_preview_endpoint
from app.source_connection import pinned_connection
from app.source_http import SourceUnavailable, public_address


class MobileProxy(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, preview):
        self.preview = urlsplit(preview).hostname if preview and local_preview_endpoint(preview) else None
        super().__init__(("127.0.0.1", 0), MobileConnection)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def connect(self, host, port):
        if self.preview and (host, port) == (self.preview, 5443):
            return socket.create_connection(("127.0.0.1", port), timeout=8)
        if port not in {80, 443} or not host or any(c in host for c in "/?#@%\\"):
            raise ValueError("Ungültiges Netzwerkziel")
        authority = f"[{host}]" if ":" in host else host
        _, _, _, addresses = public_address(f"https://{authority}:{port}")
        return pinned_connection(addresses)(None, 8)


class MobileConnection(socketserver.StreamRequestHandler):
    rbufsize = 0

    def read_exact(self, size):
        data = bytearray()
        while len(data) < size:
            chunk = self.request.recv(size - len(data))
            if not chunk:
                raise OSError("Verbindung beendet")
            data.extend(chunk)
        return bytes(data)

    def handle(self):
        self.request.settimeout(8)
        try:
            version, count = self.read_exact(2)
            if version != 5 or 0 not in self.read_exact(count):
                return
            self.request.sendall(b"\x05\x00")
            version, command, _, kind = self.read_exact(4)
            if version != 5 or command != 1 or kind not in {1, 3, 4}:
                return
            if kind == 3:
                host = self.read_exact(self.read_exact(1)[0]).decode("ascii")
            else:
                host = socket.inet_ntop(socket.AF_INET if kind == 1 else socket.AF_INET6, self.read_exact(4 if kind == 1 else 16))
            with self.server.connect(host, int.from_bytes(self.read_exact(2))) as remote:
                self.request.sendall(b"\x05\x00\x00\x01" + bytes(6))
                sockets = [self.request, remote]
                while ready := select.select(sockets, [], [], 30)[0]:
                    for source in ready:
                        chunk = source.recv(65536)
                        if not chunk:
                            return
                        (remote if source is self.request else self.request).sendall(chunk)
        except (OSError, ValueError, SourceUnavailable):
            return
