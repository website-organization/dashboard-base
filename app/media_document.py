from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from app.media_css import css_resources
from app.media_srcset import srcset_addresses
from app.source_empty_image import EmptyImageContext
from app.source_visibility import SourceVisibility


class MediaDocument(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.base = url
        self.has_base = False
        self.references = []
        self.style = None
        self.visibility = SourceVisibility(False)
        self.current_hidden = False
        self.image_context = EmptyImageContext()

    def add(self, value, kind, alt="", empty_fallback=False):
        if value:
            entry = {"url": value, "base": self.base, "kind": kind, "alt": alt}
            if self.current_hidden and kind in {"img", "source", "image", "poster"}:
                entry["initially_hidden"] = True
            if empty_fallback:
                entry["empty_failed_fallback"] = True
            self.references.append(entry)

    def css(self, content):
        for value, kind in css_resources(content):
            self.add(value, kind)

    def handle_starttag(self, tag, attributes):
        values = {name: value or "" for name, value in attributes}
        self.image_context.start(tag, values)
        self.current_hidden = not self.visibility.start(tag, values)
        if "xml:base" in values:
            self.has_base = True
        if tag == "base" and values.get("href") and not self.has_base:
            self.base, self.has_base = urljoin(self.base, values["href"]), True
        if values.get("style"):
            self.css(values["style"])
        if tag == "style":
            self.style = []
        if tag in {"img", "source", "video", "audio", "embed"} or tag == "input" and values.get("type", "").lower() == "image":
            for name in ["src", "data-src", "data-original", "data-lazy-src"]:
                self.add(values.get(name), tag, values.get("alt") or "", tag == "img" and self.image_context.allows(values))
        if tag in {"img", "source", "link"}:
            for name in ["srcset", "data-srcset", "imagesrcset"]:
                for address in srcset_addresses(values.get(name) or ""):
                    self.add(address, tag, values.get("alt") or "")
        if tag == "video":
            self.add(values.get("poster"), "poster")
        if tag == "object":
            self.add(values.get("data"), "object")
        if tag in {"image", "use"}:
            self.add(values.get("href") or values.get("xlink:href"), tag)
        if tag == "link":
            relations = set((values.get("rel") or "").lower().split())
            if "stylesheet" in relations:
                self.add(values.get("href"), "stylesheet")
            elif (
                relations & {"icon", "apple-touch-icon", "mask-icon"}
                or "preload" in relations
                and values.get("as") in {"image", "font", "video", "audio"}
            ):
                self.add(values.get("href"), "link")

    def handle_data(self, content):
        if self.style is not None:
            self.style.append(content)

    def handle_endtag(self, tag):
        self.image_context.end(tag)
        self.visibility.end(tag)
        if tag == "style" and self.style is not None:
            self.css("".join(self.style))
            self.style = None

    def media(self):
        result, seen = [], {}
        for entry in self.references:
            address = urljoin(entry["base"], entry["url"])
            try:
                parsed = urlsplit(address)
                accepted = parsed.scheme in {"http", "https"} and parsed.hostname and parsed.port in {None, 80, 443}
            except ValueError:
                accepted = False
            if not accepted or parsed.username is not None or parsed.password is not None:
                continue
            if len(address) > 4096 or any(ord(character) < 33 or ord(character) == 127 for character in address):
                continue
            key = address, entry["kind"]
            if key not in seen:
                result.append({"url": address, "kind": entry["kind"], "alt": entry["alt"]})
                if entry.get("initially_hidden"):
                    result[-1]["initially_hidden"] = True
                if entry.get("empty_failed_fallback"):
                    result[-1]["empty_failed_fallback"] = True
                seen[key] = len(result) - 1
            elif not entry.get("initially_hidden"):
                result[seen[key]].pop("initially_hidden", None)
            if not entry.get("empty_failed_fallback"):
                result[seen[key]].pop("empty_failed_fallback", None)
        return result
