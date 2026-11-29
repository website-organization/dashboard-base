import hashlib
import http.client
import socket
import ssl
from email.message import Message
from urllib.parse import urlsplit

from app.local_preview_configuration import local_preview_endpoint
from app.site_health_result import inspection_result
from app.source_http import SourceUnavailable, pinned_connection, public_address


def probe_site(url, authorization=None):
    if local_preview_endpoint(url):
        parsed = urlsplit(url)
        host, port = parsed.hostname, parsed.port
        addresses = [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("127.0.0.1", port))]
    else:
        parsed, host, port, addresses = public_address(url)
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise SourceUnavailable("Website-Prüfung benötigt eine feste Startadresse")
    if authorization and parsed.scheme != "https":
        raise SourceUnavailable("Prüfzugang darf ausschließlich über HTTPS verwendet werden")
    if parsed.scheme == "https":
        connection = http.client.HTTPSConnection(host, port, timeout=8, context=ssl.create_default_context())
    else:
        connection = http.client.HTTPConnection(host, port, timeout=8)
    connection._create_connection = pinned_connection(addresses)
    try:
        headers = {"User-Agent": "WebsiteProject-Health/1.0", "Accept-Encoding": "identity"}
        if authorization:
            headers["Authorization"] = authorization
        connection.request("GET", "/", headers=headers)
        response = connection.getresponse()
        message = Message()
        message["Content-Type"] = response.getheader("Content-Type", "")
        content = response.read(1048577) if response.status == 200 else b""
        if response.status == 200 and response.length not in {None, 0}:
            raise SourceUnavailable("Website-Antwort ist unvollständig")
        location = response.getheader("Location", "") if parsed.scheme == "http" else ""
        if len(location) > 4096:
            location = ""
        return {
            "status": response.status,
            "location": location,
            "html": message.get_content_type() == "text/html" and bool(content) and len(content) <= 1048576,
            "release": response.getheader("X-Website-Release", ""),
            "content_sha256": hashlib.sha256(content).hexdigest() if response.status == 200 and len(content) <= 1048576 else None,
        }
    except (OSError, http.client.HTTPException, UnicodeError):
        raise SourceUnavailable("Website-Verbindung oder TLS-Prüfung fehlgeschlagen") from None
    finally:
        connection.close()


def inspect_site(url, authorization=None, anonymous_status=401):
    parsed = urlsplit(url)
    local = local_preview_endpoint(url) and parsed.scheme == "https"
    if parsed.scheme != "https" or not parsed.hostname or parsed.port not in {None, 443} and not local:
        raise SourceUnavailable("HTTPS-Website erforderlich")
    details = {}
    for kind, address, credential in [
        ("http", "http://" + parsed.hostname + (":5080" if local else ""), None),
        ("https_anonymous", url, None),
        ("https", url, authorization),
    ]:
        if kind == "https" and authorization is None:
            details[kind] = details["https_anonymous"]
            continue
        try:
            details[kind] = probe_site(address, credential)
        except SourceUnavailable:
            details[kind] = {"status": None, "html": False, "location": ""}
    return inspection_result(details, url, authorization, anonymous_status)
