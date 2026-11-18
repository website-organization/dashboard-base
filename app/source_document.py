import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from app.media_document import MediaDocument
from app.source_behavior import SourceBehavior
from app.source_forms import SourceForms
from app.source_visibility import SourceVisibility


class SourceDocument(HTMLParser):
    CDATA_CONTENT_ELEMENTS = (*HTMLParser.CDATA_CONTENT_ELEMENTS, "textarea")

    def __init__(self, url, include_hidden=True, identity_url=None, browser_urls=False):
        super().__init__(convert_charrefs=True)
        self.url = identity_url or url
        self.base_url = url
        self.browser_urls = browser_urls is True
        self.has_base = False
        self.visibility = SourceVisibility(include_hidden)
        self.title = []
        self.in_title = False
        self.text = []
        self.links = []
        self.resources = MediaDocument(url)
        self.controls = SourceForms(url)
        self.behavior = SourceBehavior(url)
        self.anchor = None
        self.anchors = set()
        self.viewport = False
        self.language = ""

    def feed(self, content):
        self.resources.feed(content)
        self.behavior.feed(content)
        super().feed(content)

    def close(self):
        self.resources.close()
        self.behavior.close()
        super().close()

    def address(self, value):
        try:
            value = value.translate({9: None, 10: None, 13: None}) if value and self.browser_urls else value
            if value and any(ord(character) < 32 or ord(character) == 127 for character in value):
                return None
            address = urljoin(self.base_url, value or "")
            parsed = urlsplit(address)
            if parsed.port == 0:
                return None
        except ValueError:
            return None
        if parsed.scheme not in {"http", "https", "mailto", "tel"} or parsed.username is not None or parsed.password is not None:
            return None
        if len(address) > 4096 or any(ord(character) < 32 for character in address):
            return None
        return address

    def handle_starttag(self, tag, attributes):
        values = {name: value or "" for name, value in attributes}
        if tag == "html":
            language = values.get("lang", values.get("xml:lang", "")).strip()
            if language.casefold() == "gb":
                language = "en"
            if len(language) <= 64 and re.fullmatch(r"(?:[A-Za-z]{2,8}|[ix])(?:-[A-Za-z0-9]{1,8})*", language):
                self.language = language
        if not self.visibility.start(tag, values):
            if tag in {"input", "textarea", "select", "button"}:
                self.controls.hide(values)
            return
        if tag == "base" and not self.has_base:
            address = self.address(values.get("href"))
            if address and urlsplit(address).scheme in {"http", "https"}:
                self.base_url, self.has_base = address, True
        if values.get("id"):
            self.anchors.add(values["id"])
        if tag == "a" and values.get("name"):
            self.anchors.add(values["name"])
        if tag == "meta" and values.get("name", "").lower() == "viewport":
            self.viewport = bool(re.search(r"\bwidth\s*=\s*device-width\b", values.get("content", ""), re.IGNORECASE))
        self.controls.start(tag, values, self.address)
        if tag == "title":
            self.in_title = True
        if tag == "a":
            href = values.get("href")
            if href and href.startswith("#") and not self.has_base:
                href = urljoin(self.url, href)
            address = self.address(href) if "href" in values else None
            absolute = bool(address and (urlsplit(values.get("href", "")).scheme or urlsplit(values.get("href", "")).netloc))
            self.anchor = {"url": address, "text": values.get("aria-label", ""), "absolute": absolute} if address else None

    def handle_endtag(self, tag):
        if not self.visibility.end(tag):
            return
        self.controls.end(tag)
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None

    def handle_data(self, content):
        if not self.visibility.data():
            return
        textarea = self.controls.field is not None and self.controls.field["type"] == "textarea"
        self.controls.data(content)
        if textarea:
            content = unescape(content)
        value = " ".join(content.split())
        if not value:
            return
        if self.in_title:
            self.title.append(value)
        else:
            self.text.append(value)
        if self.anchor is not None:
            self.anchor["text"] += (" " if self.anchor["text"] else "") + value

    def document(self):
        links = self.links + ([self.anchor] if self.anchor is not None else [])
        return {
            **({"language": self.language} if self.language else {}),
            "url": self.url,
            "title": " ".join(self.title),
            "text": self.text,
            "links": links,
            "media": self.resources.media(),
            "forms": self.controls.forms,
            "anchors": sorted(self.anchors),
            "viewport": self.viewport,
            "behavior_version": 2,
            "interactive_elements": self.behavior.elements,
            "scripts": self.behavior.scripts,
        }
