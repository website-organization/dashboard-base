import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


class UmapReferences(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.values = base, []
        self.scan_text = False

    def add(self, address, kind):
        url = urljoin(self.base, unescape(address).strip())
        parsed = urlsplit(url)
        public = parsed.scheme in {"https", "http"} and parsed.hostname and parsed.port in {None, 80, 443}
        contact = kind == "LINK" and parsed.scheme in {"mailto", "tel"}
        if not (public or contact) or parsed.username or parsed.password or len(url) > 4096:
            raise ValueError("Originalkarte enthält eine noch nicht unterstützte Medien- oder Linkadresse")
        if any(ord(character) < 33 or ord(character) == 127 for character in url):
            raise ValueError("Originalkarte enthält eine nicht eindeutig erfasste Medien- oder Linkadresse")
        if kind == "LINK" and parsed.path.casefold().endswith(".pdf"):
            kind = "DOWNLOAD"
        value = {"kind": kind, "url": url}
        if value not in self.values:
            self.values.append(value)

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag in {"img", "source", "iframe", "video", "audio"} and values.get("src"):
            self.add(values["src"], "FRAME" if tag in {"iframe", "video", "audio"} else "MEDIA")
        if tag == "a" and values.get("href"):
            self.add(values["href"], "LINK")

    def handle_data(self, text):
        if self.scan_text:
            for address in re.findall(r'https?://[^\s<>"\[\]{}]+', text):
                self.add(address.rstrip(".,;"), "LINK")


def popup_references(text, base, properties):
    for key, value in properties.items():
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            text = text.replace("{" + key + "}", str(value))
    parser = UmapReferences(base)
    parser.feed(text)
    patterns = [
        (r"(?<!\{)\{\{\{([^{}]+)\}\}\}(?!\})", "FRAME"),
        (r"(?<!\{)\{\{(?!\{)([^{}]+)\}\}(?!\})", "MEDIA"),
        (r"\[\[([^\[\]]+)\]\]", "LINK"),
    ]
    remaining = text
    for pattern, kind in patterns:
        for match in re.finditer(pattern, text):
            parser.add(match[1].split("|", 1)[0], kind)
        remaining = re.sub(pattern, " ", remaining)
    parser.reset()
    parser.scan_text = True
    parser.feed(remaining)
    return parser.values


def embedded_map_assets(maps):
    result = []
    for map_index, value in enumerate(maps):
        locations = [(value["configuration"]["properties"], ["configuration", "properties"])]
        for layer_index, layer in enumerate(value["layers"]):
            locations.append((layer["data"].get("_umap_options", {}), ["layers", layer_index, "data", "_umap_options"]))
            locations.extend(
                (feature["properties"], ["layers", layer_index, "data", "features", feature_index, "properties"])
                for feature_index, feature in enumerate(layer["data"]["features"])
            )
        for properties, prefix in locations:
            label = str(properties.get("name", value["configuration"]["properties"].get("name", "")))
            fields = [(key, item, [*prefix, key]) for key, item in properties.items() if isinstance(item, str)]
            fields.extend(
                (key, item, [*prefix, "_umap_options", key]) for key, item in properties.get("_umap_options", {}).items() if isinstance(item, str)
            )
            for key, text, path in fields:
                if key == "iconUrl" and text:
                    parser = UmapReferences(value["url"])
                    parser.add(text, "MEDIA")
                    references = parser.values
                else:
                    references = popup_references(text, value["url"], properties)
                for reference in references:
                    result.append({**reference, "map": map_index, "control": value["control"], "source_path": path, "label": label})
                    if len(result) > 20000:
                        raise ValueError("Originalkarte überschreitet ihre begrenzte Medien- und Linkmenge")
    return result


def map_popup_media(assets):
    result, known = [], set()
    for entry in assets:
        if entry["kind"] == "MEDIA" and entry["url"] not in known:
            result.append({"url": entry["url"], "kind": "map-popup", "alt": entry["label"], "initially_hidden": True})
            known.add(entry["url"])
    return result


def collect_umap_assets(page):
    assets = embedded_map_assets(page.get("embedded_maps", []))
    page["embedded_map_assets"] = assets
    page["media"] = [entry for entry in page["media"] if entry["kind"] != "map-popup"] + map_popup_media(assets)
