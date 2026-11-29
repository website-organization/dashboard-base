import hashlib
import re
from collections import defaultdict
from email.message import Message
from urllib.parse import urljoin, urlsplit

from app.build_artifact_records import artifact_records
from app.source_function_inventory import inventory_digest
from app.source_map_menu_evidence import map_menu_binding
from app.source_scripts import script_origin, script_text

dynamic_module = re.compile(r"""\bimport\(\s*["']([^"']+)["']\s*\)""")
visitor_module = re.compile(r"/(?:printer|autocomplete)(?:\.[a-f0-9]+)?\.js$")


def archived_handler_imports(build_id, source, handlers):
    runtime = defaultdict(set)
    source_digest = inventory_digest(source)
    for page, entry in enumerate(source["pages"]):
        for frame in entry.get("embedded_maps", []):
            runtime[page, script_origin(frame["url"])].add(inventory_digest({"map_browser_runtime": map_menu_binding(frame)}))
    records = []
    for handler in handlers:
        parent = handler["url"]
        targets = {
            urljoin(parent, path)
            for section in handler["sections"]
            for path in dynamic_module.findall(section["excerpt"])
            if path.startswith(("./", "../")) and visitor_module.search(urlsplit(path).path)
        }
        for url in sorted(targets):
            groups = defaultdict(list)
            for page in handler["pages"]:
                groups[tuple(sorted({source_digest, *runtime[page, script_origin(parent)]}))].append(page)
            for identities, pages in groups.items():
                rows = list(
                    [
                        row
                        for row in artifact_records("resources", build_id)
                        if (row.build_id == build_id) and (row.source_sha256 in identities) and (row.url == url)
                    ]
                )
                if not rows or len({(row.sha256, row.content_type, row.final_url) for row in rows}) != 1:
                    continue
                row = rows[0]
                if script_origin(row.final_url) != script_origin(parent):
                    continue
                if row.size != len(row.content) or row.sha256 != hashlib.sha256(row.content).hexdigest():
                    raise ValueError("Nachgeladenes Original-Kartenmodul stimmt nicht mit seiner gesicherten Antwort überein")
                message = Message()
                message["Content-Type"] = row.content_type
                if message.get_content_type() not in {"application/javascript", "application/x-javascript", "text/javascript", "text/ecmascript"}:
                    continue
                text = script_text(row.content, message)
                records.append(
                    {
                        "url": url,
                        "sha256": row.sha256,
                        "pages": pages,
                        "imported_by": {"url": parent, "sha256": handler["sha256"]},
                        "sections": [{"first_line": 1, "last_line": len(text.splitlines()), "excerpt": text}],
                    }
                )
    return records
