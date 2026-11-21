from urllib.parse import urldefrag

from app.source_navigation_languages import navigation_languages
from app.source_navigation_literal import navigation_literal
from app.source_routes import page_routes


def source_navigation_data(source, page_index, library):
    page = source["pages"][page_index]
    captured = navigation_literal(page)
    if captured is None:
        return None
    routes = page_routes(source)
    known = set(routes) | {entry["url"] for entry in page["links"]}
    targets = []

    def local(address):
        canonical, fragment = urldefrag(address)
        if canonical not in known:
            raise ValueError("Originalnavigation benötigt ihr tatsächlich vollständig erfasstes ursprüngliches Linkziel: " + address)
        targets.append(address)
        return routes.get(canonical, canonical) + ("#" + fragment if fragment else "")

    def branches(entries):
        return [{**entry, "href": local(entry["href"]), "children": branches(entry["children"])} for entry in entries]

    languages, media = navigation_languages(source, page_index, library, captured["original"]["lang"])
    if len(languages) < 2:
        raise ValueError("Originalnavigation benötigt ihre vollständige tatsächlich erfasste mehrsprachige Bedienung")
    return {
        "definition": {
            "entries": branches(captured["entries"]),
            "languages": [{**entry, "href": local(entry["href"])} for entry in languages],
            "current": routes[page["url"]],
            "language": captured["original"]["lang"],
        },
        "evidence": {key: value for key, value in captured.items() if key != "entries"},
        "media": media,
        "original_targets": targets,
        "decisions": [
            {
                "kind": "ORIGINAL_DOCUMENT_NAVIGATION_LANGUAGE_DIFFERENCE",
                "document_language": page.get("language"),
                "navigation_language": captured["original"]["lang"],
                "action": "Keep original page information and explicitly identify the original navigation's own language.",
            }
        ]
        if page.get("language") != captured["original"]["lang"]
        else [],
    }
