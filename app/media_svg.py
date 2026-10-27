import gzip
from urllib.parse import urlsplit
from xml.etree.ElementTree import TreeBuilder, tostring

from defusedxml.ElementTree import DefusedXMLParser

from app.media_css import css_addresses


class MediaTreeBuilder(TreeBuilder):
    def pi(self, target, data):
        raise ValueError("SVG-Verarbeitungsanweisungen sind nicht erlaubt")


def svg_content(content):
    if len(content) > 2 * 1024 * 1024:
        raise ValueError("SVG-Quelle ist zu groß")
    parser = DefusedXMLParser(target=MediaTreeBuilder(), forbid_dtd=True, forbid_entities=True, forbid_external=True)
    parser.feed(content)
    root = parser.close()
    if root.tag not in {"svg", "{http://www.w3.org/2000/svg}svg"}:
        raise ValueError("SVG-Einstieg fehlt")
    forbidden = {"script", "foreignobject", "iframe", "object", "embed", "animate", "animatemotion", "animatetransform", "set", "discard"}
    stack = [(root, 0)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > 10000 or depth > 64:
            raise ValueError("SVG-Struktur ist zu groß")
        name = node.tag.rsplit("}", 1)[-1].lower()
        if name in forbidden:
            raise ValueError("Aktiver SVG-Inhalt ist nicht erlaubt")
        for key, value in node.attrib.items():
            attribute = key.rsplit("}", 1)[-1].lower()
            if key == "{http://www.w3.org/XML/1998/namespace}base":
                raise ValueError("SVG-Basisadressen dürfen lokale Ressourcen nicht umleiten")
            if attribute.startswith("on"):
                raise ValueError("SVG-Ereignishandler sind nicht erlaubt")
            if attribute == "href":
                if name == "a":
                    if urlsplit(value).scheme not in {"", "https", "http", "mailto", "tel"}:
                        raise ValueError("SVG-Verweis ist nicht erlaubt")
                elif not value.startswith("#") and not value.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
                    raise ValueError("SVG-Ressource ist nicht selbstständig")
            css_attribute = attribute in {
                "style",
                "fill",
                "stroke",
                "filter",
                "mask",
                "clip-path",
                "cursor",
                "marker-start",
                "marker-mid",
                "marker-end",
            }
            if css_attribute and any(not address.startswith("#") for address in css_addresses(value)):
                raise ValueError("Externe SVG-Ressource ist nicht erlaubt")
        if name == "style" and any(not address.startswith("#") for address in css_addresses(node.text or "")):
            raise ValueError("Externe SVG-Styles sind nicht erlaubt")
        stack.extend((child, depth + 1) for child in node)
    serialized = tostring(root, encoding="utf-8", xml_declaration=True)
    return gzip.compress(serialized, mtime=0)
