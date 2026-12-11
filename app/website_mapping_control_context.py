from collections import defaultdict


def rendered_control_index(items):
    views = defaultdict(dict)
    for item in items:
        if item["kind"] == "RENDERED_CONTROL":
            for origin in item["origins"]:
                views[origin["page"], origin["width"]][origin["position"]] = item
    return views


def control_script_evidence(controls, scripts):
    anchors = set()
    for item in controls:
        attributes = item["source"].get("attributes", {})
        for key in ("aria-label", "href", "action"):
            value = attributes.get(key)
            if value and len(value) >= 8:
                anchors.add(value)
    evidence = []
    for index, script in enumerate(scripts):
        text = script.get("text") or ""
        if "google.maps." not in text:
            continue
        matches = sorted((text.index(anchor), anchor) for anchor in anchors if anchor in text)
        if matches:
            excerpts = [text] if len(text) <= 4096 else [text[max(0, start - 300) : start + len(anchor) + 300] for start, anchor in matches]
            evidence.append({"script_position": index, "matching_literals": [anchor for _, anchor in matches], "excerpts": excerpts})
    return evidence


def rendered_control_context(item, pages, views):
    value = item["source"]
    if not value.get("attributes", {}).get("aria-label") and value.get("tag") != "iframe":
        return []
    contexts = {}
    for origin in item["origins"]:
        page, width, position = origin["page"], origin["width"], origin["position"]
        view = views[page, width]
        neighbors = [view[index] for index in range(position - 3, position + 4) if index != position and index in view]
        key = (page, position, *(entry["id"] for entry in neighbors))
        if key not in contexts:
            evidence = control_script_evidence([item, *neighbors], pages[page].get("scripts", []))
            if not evidence:
                continue
            contexts[key] = {
                "page_url": pages[page]["url"],
                "page_title": pages[page].get("title"),
                "widths": [],
                "position": position,
                "nearby_controls": [{"id": other["id"], "control": other["source"]} for other in neighbors],
                "script_evidence": evidence,
            }
        contexts[key]["widths"].append(width)
    return list(contexts.values())
