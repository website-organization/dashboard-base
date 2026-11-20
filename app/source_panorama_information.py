import re

from app.agent_files import website_path
from app.source_panorama_attribution import panorama_information_links


def panorama_information_data(tour, library, player_information, copyright_entries, page):
    texts, images, labels = [], [], []
    for original in tour.get("skin_images", []):
        if not original.get("informative"):
            continue
        entry = library.get(original["url"])
        facts = entry.get("source_information") if entry else None
        if not facts or facts.get("uncertain"):
            raise ValueError("Original-Rundgangsinformationen sind noch nicht vollständig unabhängig gelesen")
        if facts["kind"] in {"TEXT_GRAPHIC", "VISUAL_CONTENT"}:
            texts.extend(facts["texts"])
        if facts["kind"] == "TEXT_GRAPHIC":
            labels.append(re.sub(r"^(?:Navi|Icon)[-_]", "", original["label"]))
        if facts["kind"] == "VISUAL_CONTENT":
            width, height = entry["width"], entry["height"]
            if any(type(side) is not int or side <= 0 for side in [width, height]):
                raise ValueError("Rundgangs-Informationsgrafik benötigt ihre geprüften Bildmaße")
            images.append({"label": original["label"], "path": website_path(entry["path"], media=True), "width": width, "height": height})
    data = {
        "initial": tour["initial"],
        "navigation": tour["navigation"],
        "texts": list(dict.fromkeys([*texts, *(entry["text"] for entry in player_information), *(entry["text"] for entry in copyright_entries)])),
        "links": panorama_information_links(player_information),
        "player_information": player_information,
        "provenance": {"texts": [entry["text"] for entry in player_information], "links": panorama_information_links(player_information)},
        "images": images,
        "information_label": next((label for label in labels if label), page.get("title") or "Information"),
    }
    return data
