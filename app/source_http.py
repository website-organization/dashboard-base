import gzip
import http.client
import ipaddress
import socket
import ssl
import time
import zlib
from io import BytesIO
from urllib.parse import quote, urldefrag, urljoin, urlsplit

from app.source_capture_archive import capture_source_response
from app.source_capture_replay import replay_captured_response
from app.source_connection import pinned_connection as pinned_connection
from app.source_cookies import RedirectCookies
from app.source_errors import SourceUnavailable as SourceUnavailable
from app.source_http_request import send_source_request
from app.source_request_lock import serialized_capture_request


class SourceHttpError(SourceUnavailable):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Website antwortet mit HTTP {status}")


class SourceNotHtml(SourceUnavailable):
    def __init__(self, message, final_url=None, content_type=None):
        super().__init__(message)
        self.final_url, self.content_type = final_url, content_type


def public_address(url):
    if not isinstance(url, str):
        raise SourceUnavailable("Website-URL muss Text sein")
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").rstrip(".").encode("idna").decode().lower()
        valid = (
            isinstance(url, str)
            and len(url) <= 4096
            and parsed.scheme in {"http", "https"}
            and parsed.username is None
            and parsed.password is None
            and parsed.port in {None, 80, 443}
            and host
            and host != "localhost"
            and not host.endswith((".localhost", ".local", ".internal"))
            and not any(ord(character) < 33 or ord(character) == 127 for character in url)
        )
    except (ValueError, UnicodeError, AttributeError):
        valid = False
    if not valid:
        raise SourceUnavailable("Öffentliche HTTP-Website ohne Zugangsdaten erforderlich")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not addresses:
            raise SourceUnavailable("Website-DNS ohne Adresse")
        for _, _, _, _, address in addresses:
            ip = ipaddress.ip_address(address[0])
            mapped = getattr(ip, "ipv4_mapped", None)
            if not ip.is_global or ip.is_multicast or mapped is not None and not mapped.is_global:
                raise SourceUnavailable("Private und besondere Netzwerkziele sind gesperrt")
    except (OSError, ValueError):
        raise SourceUnavailable("Website-DNS nicht verfügbar") from None
    return parsed, host, port, addresses[:4]


@serialized_capture_request
def fetch_public(
    url, maximum_bytes=1048576, timeout=20, allow_gzip=False, html_only=False, redirect_cookies=None, response_metadata=None, catalog_request=None
):
    if catalog_request is None:
        archived = replay_captured_response(url, maximum_bytes, html_only, response_metadata)
        if archived is not None:
            return archived
    deadline = time.monotonic() + timeout
    current = url
    cookies = redirect_cookies or RedirectCookies()
    for _ in range(6):
        if time.monotonic() >= deadline:
            raise SourceUnavailable("Website-Zeitlimit überschritten")
        parsed, host, port, addresses = public_address(current)
        current = urldefrag(current)[0]
        remaining = max(0.1, min(10, deadline - time.monotonic()))
        if parsed.scheme == "https":
            connection = http.client.HTTPSConnection(host, port, timeout=remaining, context=ssl.create_default_context())
        else:
            connection = http.client.HTTPConnection(host, port, timeout=remaining)
        connection._create_connection = pinned_connection(addresses)
        try:
            path = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
            if parsed.query:
                path += "?" + quote(parsed.query, safe="=&;%/?:@!$'()*+,-._~")
            send_source_request(connection, current, path, cookies.headers(current), catalog_request)
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                if catalog_request is not None:
                    raise SourceUnavailable("Nachgeladene Original-Produktabfrage darf nicht weitergeleitet werden")
                location = response.getheader("Location")
                if not location or any(ord(character) < 33 or ord(character) == 127 for character in location):
                    raise SourceUnavailable("Website-Weiterleitungsziel fehlt")
                current = urldefrag(urljoin(current, location))[0]
                cookies.receive(response)
                continue
            encoding = response.getheader("Content-Encoding", "identity").lower()
            if response.status != 200:
                raise SourceHttpError(response.status)
            if encoding not in ({"identity", "gzip", "x-gzip"} if allow_gzip else {"identity"}):
                raise SourceUnavailable("Website-Antwort ist nicht direkt lesbar")
            content_type = response.getheader("Content-Type", "")
            non_html = html_only and content_type.partition(";")[0].strip().lower() != "text/html"
            response_limit = 20 * 1024 * 1024 if non_html else maximum_bytes
            chunks, total = [], 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise SourceUnavailable("Website-Zeitlimit überschritten")
                if connection.sock:
                    connection.sock.settimeout(min(10, remaining))
                chunk = response.read1(min(65536, response_limit + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                if total > response_limit:
                    raise SourceUnavailable("Website-Antwort ist zu groß")
            if response.length not in {None, 0}:
                raise SourceUnavailable("Website-Antwort ist unvollständig")
            content = b"".join(chunks)
            if encoding in {"gzip", "x-gzip"}:
                with gzip.GzipFile(fileobj=BytesIO(content)) as decoded:
                    content = decoded.read(response_limit + 1)
                if len(content) > response_limit:
                    raise SourceUnavailable("Entpackte Medienantwort ist zu groß")
            if response_metadata is not None:
                response_metadata["content_disposition"] = response.getheader("Content-Disposition", "")
            capture_source_response(url, current, content_type, content, response.getheader("Content-Disposition", ""))
            if non_html:
                raise SourceNotHtml("Verlinkte Ressource ist keine HTML-Seite", current, content_type)
            return current, content_type, content
        except (OSError, EOFError, http.client.HTTPException, UnicodeError, ValueError, zlib.error):
            raise SourceUnavailable("Website konnte nicht vollständig eingelesen werden") from None
        finally:
            connection.close()
    raise SourceUnavailable("Zu viele Website-Weiterleitungen")
