import hashlib
import http.client
import ssl
from email.message import Message
from urllib.parse import urlsplit

from app.source_http import SourceUnavailable, pinned_connection, public_address


def probe_site(url, authorization=None):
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
    if parsed.scheme != "https" or not parsed.hostname or parsed.port not in {None, 443}:
        raise SourceUnavailable("HTTPS-Website erforderlich")
    details, failures = {}, []
    for kind, address, credential in [
        ("http", "http://" + parsed.hostname, None),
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
    http = details["http"]
    try:
        redirect = urlsplit(http["location"])
        redirected = redirect.scheme == "https" and redirect.hostname == parsed.hostname and redirect.port in {None, 443}
        redirected = redirected and redirect.username is None and redirect.password is None and redirect.path in {"", "/"}
        redirected = redirected and not redirect.query and not redirect.fragment
    except ValueError:
        redirected = False
    if http["status"] not in {301, 302, 307, 308} or not redirected:
        failures.append("HTTP_REDIRECT_FAILED")
    if details["https"]["status"] != 200 or not details["https"]["html"]:
        failures.append("HTTPS_CONTENT_FAILED")
    if authorization and details["https_anonymous"]["status"] != anonymous_status:
        failures.append("PREVIEW_AUTH_FAILED")
    return {"status": "FAILED" if failures else "PASSED", "failures": failures, "responses": details}
