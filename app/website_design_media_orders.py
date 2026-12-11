import re


def design_media_orders(design, elements, catalogue):
    originals = {item["id"]: item for item in catalogue["items"]}
    result = []
    for priority, position in enumerate((design or {}).get("image_positions", [])):
        if position.get("treatment") != "IMPROVE":
            continue
        urls = re.findall(r"https?://[^\s;]+", position.get("source_reference", ""))
        for url in urls:
            matching = []
            for element in elements:
                item = originals[element["id"]]
                if item["kind"] not in {"MEDIA", "RENDERED_MEDIA", "ELEMENT"}:
                    continue
                original = item.get("source")
                if isinstance(original, dict) and url in {original.get("url"), original.get("src"), original.get("current_src")}:
                    matching.append(element)
            placements = [place for element in matching for place in element.get("placements", [])]
            result.append(
                {
                    "original_reference": "design-image:" + url,
                    "source_urls": [url],
                    "action": "ENHANCE",
                    "treatment": "IMPROVE",
                    "instruction": position["instruction"],
                    "placements": placements,
                    "expected_result": position.get("message", "Sichtbar verbesserte Originalaufnahme"),
                    "priority": priority,
                }
            )
            for element in matching:
                allowed = position.get("page_ids", [])
                element["placements"] = [place for place in element.get("placements", []) if place["page_id"] in allowed]
                assigned = {place["page_id"] for place in element["placements"]}
                element["placements"].extend(
                    {
                        "page_id": page,
                        "location": position.get("placement", "Gemäß Design"),
                        "display_size": "Responsiv gemäß Design",
                        "crop": position["instruction"],
                        "improvement": position["instruction"],
                    }
                    for page in allowed
                    if page not in assigned
                )
                for place in element["placements"]:
                    if not (place.get("improvement") or "").strip():
                        place["improvement"] = position["instruction"]
                if element.get("necessity") == "UNNECESSARY":
                    element["necessity"] = "USEFUL"
                element.update(execution_target="MEDIA_PREPARATION", treatment="IMPROVE")
                element["media_work"] = {
                    "source_url": url,
                    "action": "ENHANCE",
                    "instruction": position["instruction"],
                    "expected_result": position.get("message", "Sichtbar verbesserte Originalaufnahme"),
                }
            result[-1]["placements"] = [place for element in matching for place in element.get("placements", [])]
    return result
