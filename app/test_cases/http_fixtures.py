import http.client
import socket
import unittest
from contextlib import ExitStack
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch


def address(ip="213.165.93.96", port=443):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return family, socket.SOCK_STREAM, 6, "", (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)


def framed_response(body=b"own", length=None):
    length = len(body) if length is None else length
    raw = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: " + str(length).encode() + b"\r\n\r\n" + body
    stream = BytesIO(raw)
    response = http.client.HTTPResponse(SimpleNamespace(makefile=lambda *arguments: stream))
    response.begin()
    return response


class HttpResponse:
    def __init__(self, content=b"Own response", status=200, headers=None, failure=None, chunk=None):
        self.content, self.status, self.failure, self.chunk = content, status, failure, chunk
        self.headers = {key.lower(): value for key, value in (headers or {"Content-Type": "text/html"}).items()}
        self.offset, self.closed, self.length, self.boundary = 0, False, None, None

    def getheader(self, name, default=None):
        return self.headers.get(name.lower(), default)

    def read1(self, size):
        if self.failure:
            raise self.failure
        self.boundary.now += self.boundary.read_delay
        size = min(size, self.chunk) if self.chunk else size
        result = self.content[self.offset : self.offset + size]
        self.offset += len(result)
        return result

    def close(self):
        self.closed = True


class HttpCase(unittest.TestCase):
    def setUp(self):
        boundary = ExitStack()
        self.addCleanup(boundary.close)
        self.now, self.read_delay = 100.0, 0
        self.answers, self.responses = {"own.example.invalid": [address()]}, []
        self.lookups, self.connections, self.sockets, self.connect_failures = [], [], [], 0
        boundary.enter_context(patch("app.source_http.socket.getaddrinfo", side_effect=self.dns))
        boundary.enter_context(patch("app.source_http.socket.socket", side_effect=self.socket))
        boundary.enter_context(patch("app.source_http.time.monotonic", side_effect=lambda: self.now))
        boundary.enter_context(patch("app.source_http.http.client.HTTPConnection", side_effect=self.connection))
        boundary.enter_context(patch("app.source_http.http.client.HTTPSConnection", side_effect=self.connection))

    def dns(self, host, port, **options):
        self.lookups.append((host, port))
        value = self.answers[host]
        if isinstance(value, Exception):
            raise value
        return [(family, kind, protocol, canonical, (endpoint[0], port, *endpoint[2:])) for family, kind, protocol, canonical, endpoint in value]

    def socket(self, family, kind, protocol):
        boundary = self

        class Stream:
            def __init__(self):
                self.closed, self.timeouts, self.destinations, self.bindings = False, [], [], []

            def settimeout(self, value):
                self.timeouts.append(value)

            def bind(self, value):
                self.bindings.append(value)

            def connect(self, value):
                self.destinations.append(value)
                if boundary.connect_failures:
                    boundary.connect_failures -= 1
                    raise OSError("Own controlled socket failure")

            def close(self):
                self.closed = True

        stream = Stream()
        self.sockets.append(stream)
        return stream

    def connection(self, host, port, timeout, context=None):
        response = self.responses.pop(0)
        if isinstance(response, HttpResponse):
            response.boundary = self

        class Connection:
            def __init__(self):
                self.sock, self.closed, self.requests = None, False, []
                self.host, self.port, self.timeout, self.context = host, port, timeout, context
                self.bodies = []

            def request(self, method, path, headers, body=None):
                self.requests.append((method, path, headers))
                self.bodies.append(body)
                self.sock = self._create_connection((host, port), timeout)

            def getresponse(self):
                return response

            def close(self):
                self.closed = True
                response.close()
                if self.sock:
                    self.sock.close()

        connection = Connection()
        self.connections.append(connection)
        return connection
