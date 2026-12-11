import re


def preserve_design_media(design, elements, catalogue):
    originals = {item["id"]: item for item in catalogue["items"]}
    for position in (design or {}).get("image_positions", []):
        if position.get("treatment") != "PRESERVE" or not position.get("page_ids"):
            continue
        urls = set(re.findall(r"https?://[^\s;]+", position.get("source_reference", "")))
        for element in elements:
            item = originals[element["id"]]
            if item["kind"] not in {"MEDIA", "RENDERED_MEDIA", "ELEMENT"}:
                continue
            original = item.get("source")
            if not isinstance(original, dict):
                continue
            addresses = {original.get("url"), original.get("src"), original.get("current_src")}
            if not urls.intersection(addresses):
                continue
            allowed = position["page_ids"]
            placements = [place for place in element.get("placements", []) if place["page_id"] in allowed]
            assigned = {place["page_id"] for place in placements}
            placements.extend(
                {
                    "page_id": page,
                    "location": position.get("placement", "Gemäß Design"),
                    "display_size": position["instruction"],
                    "crop": None,
                    "improvement": None,
                }
                for page in allowed
                if page not in assigned
            )
            element.update(
                necessity="REQUIRED" if element.get("necessity") == "REQUIRED" else "USEFUL",
                treatment="PRESERVE",
                reason="Ausdrückliche Erhaltungsvorgabe des Designs: " + position["instruction"],
                replacement=None,
                execution_target=None,
                media_work=None,
                placements=placements,
            )
