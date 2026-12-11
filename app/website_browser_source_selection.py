import posixpath
from pathlib import PurePosixPath

from app.website_project_imports import project_import_references


def selected_browser_files(snapshot, targets):
    indexed = {entry["path"]: entry for entry in snapshot}
    page_ids = {target["page"]["id"] for target in targets}
    pending = ["src/pages/" + target["page"]["id"] + "/main.tsx" for target in targets]
    if "src/main.tsx" in indexed:
        pending.append("src/main.tsx")
    selected = set()
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        parts = PurePosixPath(name).parts
        if len(parts) > 2 and parts[:2] == ("src", "pages") and parts[2] not in page_ids:
            continue
        if name not in indexed:
            raise ValueError("Vorschau-Stichprobe benötigt ihr tatsächliches Seitenmodul: " + name)
        selected.add(name)
        content = indexed[name].get("content")
        if content is None:
            continue
        for reference in project_import_references(PurePosixPath(name), content.encode()):
            if not reference.startswith("."):
                continue
            base = posixpath.normpath(posixpath.join(posixpath.dirname(name), reference.split("?", 1)[0].split("#", 1)[0]))
            if base.startswith("../") or base.startswith("/"):
                raise ValueError("Prüfcode-Abhängigkeit verlässt die eigene Website")
            candidates = [base, *[base + suffix for suffix in (".ts", ".tsx", ".json", ".css")], base + "/index.ts", base + "/index.tsx"]
            match = next((candidate for candidate in candidates if candidate in indexed), None)
            if match:
                pending.append(match)
    return [entry for entry in snapshot if entry["path"] in selected]


def browser_planning_target(target):
    page_id = target["page"]["id"]
    mapping = target["mapping"]
    elements = [
        {
            "id": entry["id"],
            "treatment": entry["treatment"],
            "reason": entry.get("reason"),
            "replacement": entry.get("replacement"),
            "placements": [place for place in entry.get("placements", []) if place["page_id"] == page_id],
        }
        for entry in mapping["elements"]
    ]
    return {
        key: value
        for key, value in {
            **target,
            "design": None,
            "mapping": {key: value for key, value in mapping.items() if key not in {"functions", "elements", "source_pages"}}
            | {"elements": elements},
        }.items()
        if key != "design"
    }
