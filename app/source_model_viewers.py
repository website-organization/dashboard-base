import json
import re
from email.message import Message
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urldefrag, urljoin, urlsplit

from app.source_scripts import script_text


def linked_model_viewers(page):
    origin = urlsplit(page.get("url", "")).hostname or ""
    owner = origin.removeprefix("www.")
    result = {}
    for link in page.get("links", []):
        address = urldefrag(link["url"])[0]
        target = urlsplit(address)
        host = target.hostname or ""
        if target.scheme not in {"http", "https"} or not owner or not (host == owner or host.endswith("." + owner)):
            continue
        if target.username is not None or target.password is not None or host == origin:
            continue
        if PurePosixPath(target.path).suffix.lower() not in {"", ".html", ".htm", ".php", ".asp", ".aspx"}:
            continue
        if re.search(r"(?<!\w)3[ -]?d(?!\w)", link.get("text", ""), re.IGNORECASE) or host.split(".")[0] == "3d":
            labels = result.setdefault(address, [])
            if link.get("text") and link["text"] not in labels:
                labels.append(link["text"])
    return result


class ModelViewerDocument(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title, self.language, self.section = "", "", ""
        self.models, self.catalogues = [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.language = values.get("lang") or ""
        if tag in {"script", "title"}:
            self.section = tag
        if tag == "model-viewer" and values.get("src"):
            self.models.append({k: v for k, v in values.items() if k in {"src", "alt", "poster", "camera-controls", "auto-rotate"}})

    def handle_endtag(self, tag):
        if tag == self.section:
            self.section = ""

    def handle_data(self, data):
        if self.section == "title":
            self.title += data
        if self.section == "script":
            for match in re.finditer(r'\{\s*"models"\s*:', data):
                try:
                    value, _ = json.JSONDecoder().raw_decode(data[match.start() :])
                except (ValueError, RecursionError):
                    continue
                if isinstance(value.get("models"), list) and value["models"] not in self.catalogues:
                    self.catalogues.append(value["models"])


def document_model_facts(content, content_type, address):
    message = Message()
    message["Content-Type"] = content_type
    if message.get_content_type() not in {"text/html", "application/xhtml+xml"}:
        return {"status": "UNRECOGNIZED_DOCUMENT"}
    viewer = ModelViewerDocument()
    viewer.feed(script_text(content, message))
    viewer.close()
    facts = {"title": viewer.title.strip(), "html_language": viewer.language, "browser_interaction_verified": False}
    if viewer.models:
        models = [{**entry, "src": urljoin(address, entry["src"])} for entry in viewer.models]
        return {**facts, "status": "MODEL_VIEWER_ELEMENT", "models": models}
    catalogue = viewer.catalogues[0] if len(viewer.catalogues) == 1 else []
    active = [row for row in catalogue if isinstance(row, dict) and row.get("isact") is True]
    if len(active) != 1:
        return {**facts, "status": "UNRECOGNIZED_DOCUMENT"}
    row = active[0]
    fields = ("id", "lnid", "fullname", "info", "basepath")
    if any(not isinstance(row.get(key), str) or not row[key] for key in fields if key != "info") or not isinstance(row.get("info"), dict):
        return {**facts, "status": "UNRECOGNIZED_DOCUMENT"}
    return {
        **facts,
        "status": "ACTIVE_MODEL_DECLARED",
        "model_id": row["id"],
        "model_language": row["lnid"],
        "model_filename": row["fullname"],
        "model_directory": row["basepath"],
        "declared_bytes": row.get("fsize"),
        "version": row.get("ts"),
        "model_information": row["info"],
        "other_model_ids": [item["id"] for item in catalogue if isinstance(item, dict) and isinstance(item.get("id"), str) and item is not row],
    }
