import re
from email.message import Message
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urldefrag, urljoin, urlsplit

from app.source_scripts import script_origin, script_text


def linked_booklets(page):
    owner = (urlsplit(page.get("url", "")).hostname or "").removeprefix("www.")
    result = {}
    for index, link in enumerate(page.get("links", [])):
        url = urldefrag(link["url"])[0]
        parts = urlsplit(url)
        host = parts.hostname or ""
        if not owner or parts.scheme not in {"http", "https"} or parts.username is not None or parts.password is not None:
            continue
        if host != owner and not host.endswith("." + owner):
            continue
        if PurePosixPath(parts.path).suffix.lower() not in {"", ".html", ".htm", ".php", ".asp", ".aspx"}:
            continue
        hint = (parts.path + " " + link.get("text", "")).casefold()
        if re.search(r"brochur|brosch[uü]|booklet|flip[ -]?book|folleto|брошюр", hint):
            result.setdefault(url, []).append(index)
    return result


class BookletDocument(HTMLParser):
    def __init__(self):
        super().__init__()
        self.generator, self.scripts, self.fallbacks, self.in_fallback = "", [], [], False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "meta" and (fields.get("name") or "").casefold() == "generator":
            self.generator = fields.get("content") or ""
        elif tag == "script" and fields.get("src"):
            self.scripts.append(fields["src"])
        elif tag == "noscript":
            self.in_fallback = True
        elif tag == "a" and self.in_fallback and fields.get("href"):
            self.fallbacks.append(fields["href"])

    def handle_endtag(self, tag):
        if tag == "noscript":
            self.in_fallback = False


def booklet_document(content, media_type, address):
    message = Message()
    message["Content-Type"] = media_type
    parser = BookletDocument()
    if message.get_content_type() not in {"text/html", "application/xhtml+xml"}:
        return {"status": "UNRECOGNIZED_DOCUMENT"}
    parser.feed(script_text(content, message))
    parser.close()
    configurations = {urljoin(address, src) for src in parser.scripts if PurePosixPath(urlsplit(src).path).name.casefold() == "config.js"}
    if "flip pdf" not in parser.generator.casefold() or len(configurations) != 1:
        return {"status": "UNRECOGNIZED_DOCUMENT", "generator": parser.generator}
    config = configurations.pop()
    if script_origin(config) != script_origin(address):
        return {"status": "UNSUPPORTED_CONFIG_ORIGIN", "config": config}
    return {
        "status": "FLIP_PDF",
        "generator": parser.generator,
        "config": config,
        "fallback_links": list(dict.fromkeys(urljoin(address, target) for target in parser.fallbacks)),
    }
