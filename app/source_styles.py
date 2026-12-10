import time
from email.message import Message
from urllib.parse import urljoin

from app.media_css import css_resources
from app.media_document import MediaDocument
from app.source_http import SourceUnavailable, fetch_public


def stylesheet_resources(address, deadline, cache):
    if time.monotonic() >= deadline:
        raise SourceUnavailable("Website-Stylesheets überschreiten das Einlesezeitlimit")
    if address not in cache:
        if len(cache) >= 32:
            raise SourceUnavailable("Website enthält zu viele Stylesheets")
        final, content_type, content = fetch_public(address, maximum_bytes=1024 * 1024, timeout=min(15, deadline - time.monotonic()), allow_gzip=True)
        message = Message()
        message["Content-Type"] = content_type
        if message.get_content_type() != "text/css":
            raise SourceUnavailable("Verknüpftes Website-Stylesheet ist kein CSS")
        try:
            resources = css_resources(content.decode(message.get_content_charset() or "utf-8-sig"))
            parser = MediaDocument(final)
            for value, kind in resources:
                parser.add(urljoin(final, value), kind)
            cache[address] = parser.media()
        except (ValueError, UnicodeError, LookupError):
            raise SourceUnavailable("Website-Stylesheet konnte nicht eingelesen werden") from None
    return cache[address]


def collect_styles(page, deadline, cache):
    pending = [entry["url"] for entry in page["media"] if entry["kind"] == "stylesheet"]
    media = [entry for entry in page["media"] if entry["kind"] != "stylesheet"]
    seen, failures = set(), []
    while pending:
        address = pending.pop(0)
        if address in seen:
            continue
        seen.add(address)
        try:
            resources = stylesheet_resources(address, deadline, cache)
        except SourceUnavailable as error:
            failures.append(address + ": " + str(error))
            continue
        for entry in resources:
            if entry["kind"] == "stylesheet":
                pending.append(entry["url"])
            elif entry not in media:
                media.append(entry)
    if failures:
        page["media"].extend(entry for entry in media if entry not in page["media"])
        raise SourceUnavailable("; ".join(failures))
    page["media"] = media
