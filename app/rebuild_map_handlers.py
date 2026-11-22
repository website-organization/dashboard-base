import hashlib
import re
from collections import defaultdict
from email.message import Message
from itertools import pairwise
from urllib.parse import urlsplit

from sqlalchemy import select

from app.database import database
from app.models import WebsiteOriginalView, WebsiteSourceResource
from app.rebuild_map_imports import archived_handler_imports
from app.source_function_inventory import inventory_digest
from app.source_scripts import script_origin, script_text

module_path = re.compile(r"/js/modules/(?P<name>app|request|ui/controls|autocomplete|printer)(?:\.[a-f0-9]+)?\.js$")
control_class = re.compile(r"^(?:export )?class (\w+)")
visitor_controls = {"MeasureControl", "TilelayersControl", "LocateControl", "PrintControl", "SearchControl"}
action_start = re.compile(r"^(?:async )?(?:star|openPrinter|screenshot|askForLogin)\(")


def handler_sections(name, text):
    lines = text.splitlines()
    if name in {"request", "autocomplete", "printer"}:
        intervals = [(0, len(lines))]
    elif name == "ui/controls":
        classes = [(i, match[1]) for i, line in enumerate(lines) if (match := control_class.match(line))]
        intervals = [(start, end) for (start, label), (end, _) in pairwise([*classes, (len(lines), "")]) if label in visitor_controls]
    else:
        intervals = [(i, min(i + 12, len(lines))) for i, line in enumerate(lines) if action_start.match(line)]
    return [{"first_line": start + 1, "last_line": end, "excerpt": "\n".join(lines[start:end])} for start, end in intervals if start < end]


def map_frame_origins(catalogue):
    origins = defaultdict(set)
    for item in catalogue["items"]:
        if item["kind"] == "EMBEDDED_MAP" and item["source"].get("configuration", {}).get("properties", {}).get("umap_version"):
            for reference in item["origins"]:
                origins[reference["page"]].add(script_origin(item["source"]["frame_url"]))
    return origins


def map_handler_requests(origins, views):
    requests = defaultdict(set)
    for page, proof in views:
        if page not in origins:
            continue
        for entry in proof["view"]["requests"]:
            url = entry["url"]
            if entry.get("status") != "ARCHIVED" or entry.get("resource_type") != "script":
                continue
            if module_path.search(urlsplit(url).path) and script_origin(url) in origins[page]:
                requests[url, entry["sha256"]].add(page)
    return requests


def map_handler_evidence(catalogue, views, read):
    requests = map_handler_requests(map_frame_origins(catalogue), views)
    records = []
    for item in catalogue["items"]:
        if item["kind"] != "ARCHIVED_RESPONSE":
            continue
        source = item["source"]
        pages = requests.get((source["url"], source["sha256"]))
        if not pages:
            continue
        body = read(source["resource_key"])
        if body is None or len(body) != source["size"] or hashlib.sha256(body).hexdigest() != source["sha256"]:
            raise ValueError("Kartenskript der Nachbauplanung widerspricht dem gesicherten Original")
        message = Message()
        message["Content-Type"] = source["content_type"]
        if message.get_content_type() not in {"application/javascript", "text/javascript", "application/ecmascript", "text/ecmascript"}:
            continue
        sections = handler_sections(module_path.search(urlsplit(source["url"]).path)["name"], script_text(body, message))
        if sections:
            records.append({"url": source["url"], "sha256": source["sha256"], "pages": sorted(pages), "sections": sections})
    return sorted(records, key=lambda record: record["url"])


def planning_map_handlers(build_id, source, catalogue):
    pages = list(map_frame_origins(catalogue))
    if not pages:
        return {}
    digest = inventory_digest(source)
    view = WebsiteOriginalView
    query = select(view.page_index, view.proof).where(view.build_id == build_id, view.source_sha256 == digest, view.page_index.in_(pages))
    views = database.session.execute(query)

    def read(key):
        model = WebsiteSourceResource
        query = select(model.content).where(model.build_id == build_id, model.source_sha256 == digest, model.resource_key == key)
        return database.session.scalar(query)

    records = map_handler_evidence(catalogue, views, read)
    return {"original_map_handlers": [*records, *archived_handler_imports(build_id, source, records)]} if records else {}


def scope_map_handlers(selected, page):
    for key in ("original_map_handlers", "original_map_print_layouts", "original_map_replays"):
        if key in selected:
            records = [record for record in selected.pop(key) if page in record["pages"]]
            if records:
                selected[key] = records
