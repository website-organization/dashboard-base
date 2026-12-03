from collections import Counter
from urllib.parse import urlsplit


def mapping_page_sources(page, elements, catalogue):
    originals = {item["id"]: item for item in catalogue["items"]}
    identifiers = [key for key, element in elements.items() if any(place["page_id"] == page["id"] for place in element["placements"])]
    return sorted({origin["page"] for key in identifiers for origin in originals[key]["origins"] if origin["page"] is not None})


def mapping_routes(source, pages, elements, catalogue):
    scores = {index: Counter() for index in range(len(source))}
    for item in catalogue["items"]:
        origins = {origin["page"] for origin in item["origins"] if origin["page"] is not None}
        targets = {placement["page_id"] for placement in elements[item["id"]]["placements"]}
        for index in origins:
            for target in targets:
                scores[index][target] += 1 / (len(origins) * len(targets))
    routes = {}
    for index, original in enumerate(source):
        path = urlsplit(original["url"]).path.lstrip("/") or "index.html"
        matching = [page["id"] for page in pages if page["path"].lstrip("/") == path and scores[index][page["id"]]]
        primary = matching[0] if matching else max(pages, key=lambda page: scores[index][page["id"]])["id"]
        routes[str(index)] = {
            "id": str(index),
            "page_id": primary,
            "reason": "Technische Linkauflösung aus den vorhandenen Katalogzuordnungen; ohne Zuordnungen erstes Designziel als Orientierung.",
        }
    return routes
