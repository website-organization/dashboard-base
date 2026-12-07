import time
from email.message import Message
from urllib.parse import urldefrag, urlsplit

from app.source_http import SourceUnavailable, fetch_public


def script_origin(address):
    parsed = urlsplit(address)
    return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)


def script_text(content, message):
    encoding = message.get_content_charset()
    if encoding:
        return content.decode(encoding)
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("windows-1252")


def collect_scripts(page, deadline, cache):
    scripts, seen = [], set()
    for entry in page.get("scripts", []):
        address = entry["url"]
        if address is None:
            if entry["text"].strip():
                scripts.append({"url": None, "text": entry["text"], "external": False})
            continue
        address = urldefrag(address)[0]
        if address in seen:
            continue
        seen.add(address)
        if script_origin(address) != script_origin(page["url"]):
            scripts.append({"url": address, "text": None, "external": True})
            continue
        if address not in cache:
            if len(cache) >= 32 or time.monotonic() >= deadline:
                raise SourceUnavailable("Website-Skripte überschreiten Anzahl oder Einlesezeit")
            final, content_type, content = fetch_public(
                address, maximum_bytes=256 * 1024, timeout=min(15, deadline - time.monotonic()), allow_gzip=True
            )
            message = Message()
            message["Content-Type"] = content_type
            if script_origin(final) != script_origin(page["url"]):
                raise SourceUnavailable("Website-Skript verlässt die freigegebene Website")
            if message.get_content_type() not in {"text/javascript", "application/javascript", "application/x-javascript", "text/ecmascript"}:
                raise SourceUnavailable("Verknüpftes Website-Skript besitzt keinen JavaScript-Inhaltstyp")
            try:
                cache[address] = {"url": final, "text": script_text(content, message), "external": False}
            except (UnicodeError, LookupError):
                raise SourceUnavailable("Website-Skript konnte nicht eingelesen werden") from None
            if sum(len(value["text"].encode()) for value in list(cache.values())) > 512 * 1024:
                raise SourceUnavailable("Website-Skripte sind insgesamt zu umfangreich")
            scripts.append(cache[address])
        else:
            scripts.append({"url": cache[address]["url"], "text": None, "external": False, "shared": True})
    page["scripts"] = scripts
