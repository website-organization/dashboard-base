from collections import defaultdict
from urllib.parse import urljoin

from app.source_lightbox_observations import original_lightbox_controls


def removable_empty_links(page, page_index, items):
    controls = original_lightbox_controls(page)
    observations, opened, positions = defaultdict(dict), set(), defaultdict(list)
    for item in items:
        for origin in item["origins"]:
            if origin["page"] != page_index:
                continue
            if origin["collection"] == "source" and "position" in origin and "path" not in origin:
                positions[origin["field"], origin["position"]].append(item["id"])
            if item["kind"] == "LIGHTBOX_STATE":
                opened.add(item["source"]["control"])
            if item["kind"] == "LIGHTBOX_UNAVAILABLE":
                entry = item["source"]
                valid = entry.get("reason") == "EMPTY_CONTROL" and all(type(entry.get(key)) is int for key in ["control", "width", "height"])
                if valid and min(entry["width"], entry["height"]) == 0 and max(entry["width"], entry["height"]) >= 0:
                    observations[entry["control"]][origin.get("width")] = item
    result = []
    for control, evidence in observations.items():
        if control in opened or set(evidence) != {1440, 390} or not 0 <= control < len(controls):
            continue
        original = controls[control]
        index, url = original["element"], original["url"]
        element = page["interactive_elements"][index]
        attributes = element.get("attributes", {})
        if element.get("text", "").strip() or any(attributes.get(key, "").strip() for key in ["title", "aria-label"]):
            continue
        if any(child.get("parent") == index for child in page["interactive_elements"]):
            continue
        if any(
            number != index and entry.get("tag") == "a" and urljoin(page["url"], entry.get("attributes", {}).get("href", "")) == url
            for number, entry in enumerate(page["interactive_elements"])
        ):
            continue
        if any(item["source"].get("url") != url or item["source"].get("group") != original["group"] for item in evidence.values()):
            continue
        links = [number for number, link in enumerate(page["links"]) if link["url"] == url]
        if not links or any(page["links"][number].get("text", "").strip() for number in links):
            continue
        link_positions = sorted({identifier for number in links for identifier in positions["links", number]})
        element_positions = positions["interactive_elements", index]
        if len(element_positions) != 1 or not link_positions or any(not positions["links", number] for number in links):
            continue
        result.append(
            {
                "url": url,
                "control": control,
                "link_indices": links,
                "link_positions": link_positions,
                "element_position": element_positions[0],
                "evidence": sorted({item["id"] for item in evidence.values()}),
            }
        )
    return result


def omitted_empty_link_indices(candidates, plan):
    groups = {entry["kind"]: entry for entry in plan["groups"]}
    overrides = {entry["id"]: entry for entry in plan["overrides"]}
    result = set()
    for candidate in candidates:
        actions = [overrides.get(identifier, groups["LINK"])["action"] for identifier in candidate["link_positions"]]
        element = overrides.get(candidate["element_position"], groups["ELEMENT"])["action"]
        if "OMIT" in actions:
            if set(actions) != {"OMIT"} or element != "OMIT":
                raise ValueError("Leerer Originallink benötigt dieselbe ausdrückliche Auslassungsentscheidung für Link und Bedienelement")
            result.update(candidate["link_indices"])
    return result
