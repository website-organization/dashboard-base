import hashlib
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import urljoin

from app.build_artifact_records import artifact_records
from app.source_function_inventory import inventory_digest
from app.source_scripts import script_text


class HiddenMediaMarkup(HTMLParser):
    def __init__(self, base, targets):
        super().__init__(convert_charrefs=True)
        self.base, self.targets, self.parents, self.elements = base, targets, [], []

    def handle_starttag(self, tag, attributes):
        values = {}
        for key, value in attributes:
            values.setdefault(key, value)
        if tag == "img" and urljoin(self.base, values.get("src") or "") in self.targets:
            self.elements.append({"url": urljoin(self.base, values["src"]), "tag": tag, "attributes": values, "ancestors": list(self.parents)})
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            retained = {key: value for key, value in values.items() if key in {"style", "class", "id", "hidden", "aria-hidden"}}
            self.parents.append({"tag": tag, "attributes": retained})

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.parents) - 1, -1, -1):
            if self.parents[index]["tag"] == tag:
                del self.parents[index:]
                break


def original_hidden_markup(review, build_id):
    source = review["source"]
    source_sha256 = inventory_digest(source)
    result = []
    for index, page in enumerate(source["pages"]):
        urls = {entry["url"] for entry in page.get("media", []) if entry.get("initially_hidden")}
        if not urls:
            continue
        rows = artifact_records("resources", build_id, source_sha256=source_sha256, url=page["url"])
        matches = [row for row in rows if row.sha256 == page.get("document_sha256")]
        if not matches:
            continue
        row = matches[0]
        content = row.content
        identity = {"url": row.url, "final_url": row.final_url, "sha256": row.sha256}
        if len(content) != row.size or hashlib.sha256(content).hexdigest() != row.sha256 or inventory_digest(identity) != row.resource_key:
            raise ValueError("Original-HTML für verborgene Medien widerspricht seinen gesicherten Antwortbytes")
        parser = HiddenMediaMarkup(page["url"], urls)
        message = Message()
        message["Content-Type"] = row.content_type
        parser.feed(script_text(content, message))
        if parser.elements:
            result.append(
                {
                    "source_page": index,
                    "document_url": row.url,
                    "document_sha256": row.sha256,
                    "resource_key": row.resource_key,
                    "elements": parser.elements,
                }
            )
    return result


def scope_hidden_markup(materials, page_index):
    values = materials.pop("original_hidden_media_markup", [])
    selected = [entry for entry in values if page_index is None or entry["source_page"] == page_index]
    if selected:
        materials["original_hidden_media_markup"] = selected
