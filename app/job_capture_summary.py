import json

from app.build_review_metadata import metadata_path
from app.phase_state_values import reference_key


def raw_metadata_value(values, entry):
    while isinstance(entry, dict) and set(entry) == {reference_key}:
        reference = entry[reference_key]
        if reference["kind"] != "json":
            return None
        entry = json.loads(values.files.read(reference))
    return entry


def capture_report_source(values, entry, summary_only=False, selected=None):
    source = raw_metadata_value(values, entry) or {}
    shared = raw_metadata_value(values, source.get("shared_values", {}))
    pages = []
    for index, entry in enumerate(raw_metadata_value(values, source.get("pages", []))):
        original = raw_metadata_value(values, entry)
        page = {name: metadata_path(values, original, (name,)) for name in ("url", "title", "aliases", "target_path") if name in original}
        if summary_only or selected is not None and selected != index:
            pages.append({**page, "text": [], "forms": [], "interactive_elements": [], "links": [], "media": [], "scripts": []})
            continue
        counts = metadata_path(values, original, ("_capture_counts",)) or {
            name: len(raw_metadata_value(values, original.get(name, []))) for name in ("text", "forms", "interactive_elements")
        }
        page.update(text=[], forms=[], interactive_elements=[], _capture_counts=counts)
        for field in ("links", "media", "scripts"):
            page[field] = []
            for item in raw_metadata_value(values, original.get(field, [])):
                item = raw_metadata_value(values, item)
                if set(item) == {"source_ref"}:
                    item = raw_metadata_value(values, shared[item["source_ref"]])
                page[field].append({"url": metadata_path(values, item, ("url",))} if "url" in item else {})
        pages.append(page)
    return {"source_url": metadata_path(values, source, ("source_url",)), "pages": pages}
