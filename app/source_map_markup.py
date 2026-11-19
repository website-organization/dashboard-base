import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from app.source_umap_text import umap_text


def map_address(value, base):
    if not isinstance(value, str) or not value or len(value) > 4096 or any(ord(character) <= 32 or ord(character) == 127 for character in value):
        raise ValueError("Originalkarteninhalt besitzt keine eindeutige begrenzte Adresse")
    target = "https://" + value if value.startswith("www.") else urljoin(base, value)
    parsed = urlsplit(target)
    if parsed.scheme not in {"http", "https", "mailto", "tel"} or parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
        raise ValueError("Originalkarteninhalt benötigt die Übernahme eines anderen Adresstyps")
    return target


class MapMarkup(HTMLParser):
    def __init__(self, base, media):
        super().__init__(convert_charrefs=True)
        self.base, self.media, self.nodes, self.changes = base, media, [], []
        self.stack, self.tags, self.count = [self.nodes], [], 0

    def add(self, node):
        self.count += 1
        if self.count > 10000:
            raise ValueError("Originalkarteninhalt überschreitet seine Strukturgrenze")
        self.stack[-1].append(node)

    def handle_data(self, value):
        if value:
            self.add({"kind": "text", "text": value})

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag in {"img", "map-image"}:
            if set(attrs) - {"src", "alt", "width", "height"}:
                raise ValueError("Originales Kartenbild benötigt die gesonderte Übernahme seiner weiteren Eigenschaften")
            address = map_address(attrs.get("src", ""), self.base)
            entry = self.media.get(address)
            if not entry or not all(type(entry.get(key)) is int and entry[key] > 0 for key in ["width", "height"]):
                raise ValueError("Originales Kartenbild besitzt keine gesicherte vorbereitete Bilddatei: " + address)
            self.add({"kind": "image", "url": entry["path"], "description": attrs.get("alt", ""), "width": entry["width"], "height": entry["height"]})
            return
        supported = {"p", "strong", "b", "em", "i", "h3", "h4", "ul", "ol", "li", "a", "span", "br", "hr"}
        if tag not in supported or set(attrs) - {"href", "target", "rel", "title"}:
            raise ValueError("Originalkarte enthält eine noch nicht gesondert übernommene Darstellung oder Funktion: " + tag)
        node = {"kind": "element", "tag": tag, "children": []}
        if "title" in attrs:
            if not isinstance(attrs["title"], str) or len(attrs["title"]) > 2000:
                raise ValueError("Originale Kartenbeschriftung überschreitet ihre Textgrenze")
            node["title"] = attrs["title"]
        if tag == "a":
            value = attrs.get("href", "")
            node["href"] = map_address(value, self.base)
            if value.startswith("www."):
                self.changes.append({"kind": "BARE_HOST_LINK", "original": urljoin(self.base, value), "replacement": node["href"]})
        elif set(attrs) - {"title"}:
            raise ValueError("Originalkarte besitzt weitere noch ungeprüfte Darstellungsattribute")
        self.add(node)
        if tag not in {"br", "hr"}:
            self.tags.append(tag)
            self.stack.append(node["children"])
            if len(self.tags) > 12:
                raise ValueError("Originalkarteninhalt überschreitet seine Verschachtelungsgrenze")

    def handle_endtag(self, tag):
        if tag in {"br", "hr", "img", "map-image"}:
            return
        if not self.tags or self.tags[-1] != tag:
            raise ValueError("Originalkarteninhalt besitzt eine noch nicht eindeutig übernommene HTML-Struktur")
        self.tags.pop()
        self.stack.pop()


def map_markup(value, base, media, properties=None):
    value = umap_text(value, properties or {})
    if "{{{" in value:
        raise ValueError("Eingebetteter Karteninhalt benötigt eine vollständige gesonderte Funktionsübernahme")
    value = re.sub(r"\{\{([^{}|]+)(?:\|[^{}]*)?\}\}", lambda match: '<map-image src="' + escape(match[1], quote=True) + '">', value)
    value = re.sub(
        r"\[\[([^\[\]]+)\]\]",
        lambda match: '<a href="'
        + escape(match[1].split("|", 1)[0], quote=True)
        + '">'
        + (match[1].split("|", 1)[1] if "|" in match[1] else escape(match[1]))
        + "</a>",
        value,
    )
    lines = []
    for line in value.splitlines():
        line = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", line)
        heading = re.fullmatch(r"#{1,6}\s+(.+)", line)
        lines.append("<hr>" if line.strip() == "---" else "<h3>" + heading[1] + "</h3>" if heading else line + "<br>")
    parser = MapMarkup(base, media)
    parser.feed("".join(lines))
    parser.close()
    if parser.tags:
        raise ValueError("Originalkarteninhalt besitzt nicht abgeschlossene HTML-Elemente")
    return parser.nodes, parser.changes


def map_content_text(nodes):
    blocks = {"p", "h3", "h4", "ul", "ol", "li", "br", "hr"}
    return "".join(
        node["text"] if node["kind"] == "text" else map_content_text(node.get("children", [])) + (" " if node.get("tag") in blocks else "")
        for node in nodes
    )
