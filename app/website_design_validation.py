from collections import Counter

from app.agent_files import website_path


class DesignValidationError(ValueError):
    def __init__(self, errors):
        self.validation_errors = errors
        super().__init__("\n".join(errors))


def validate_design(value):
    pages = {page["id"]: page for page in value["pages"]}
    duplicates = [key for key, count in Counter(page["id"] for page in value["pages"]).items() if count > 1]
    if duplicates:
        raise DesignValidationError(["Doppelte Zielseitenkennung: " + key for key in duplicates])
    if "__global__" in pages:
        raise DesignValidationError(["Die Kennung __global__ ist für den Gesamtplan reserviert und darf keiner Zielseite gehören."])
    paths = Counter(page["path"] for page in pages.values())
    errors = ["Doppelter Zielseitenpfad: " + path for path, count in paths.items() if count > 1]
    if "index.html" not in paths:
        errors.append("Die Startseite mit dem Seitenpfad index.html fehlt.")
    for page in pages.values():
        path = page["path"]
        if website_path(path) != path or not path.endswith(".html") or "?" in path or "#" in path:
            errors.append(f"Seite {page['id']}: ungültiger relativer HTML-Seitenpfad {path!r}.")
        seen = set()
        for index, target in enumerate(page["links"]):
            location = f"Seite {page['id']} ({path}), links[{index}]"
            if target not in pages:
                errors.append(location + f": Zielseitenkennung {target!r} existiert nicht.")
            if target in seen:
                errors.append(location + f": Zielseitenkennung {target!r} ist mehrfach verknüpft.")
            seen.add(target)
    for entry in [*value.get("improvements", []), *value.get("image_positions", [])]:
        if set(entry["page_ids"]) - pages.keys():
            errors.append("Mehrwert oder Bildposition verweist auf fehlende Zielseiten.")
    if errors:
        raise DesignValidationError(errors)
    reachable, pending = set(), [next(page["id"] for page in pages.values() if page["path"] == "index.html")]
    while pending:
        key = pending.pop()
        if key not in reachable:
            reachable.add(key)
            pending.extend(pages[key]["links"])
    if unreachable := pages.keys() - reachable:
        raise DesignValidationError(["Von der Startseite nicht erreichbar: " + key for key in sorted(unreachable)])
    return value
