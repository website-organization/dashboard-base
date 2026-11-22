import json
import re
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from app.source_capture_archive import capture_count_limit
from app.source_scripts import script_origin


def booklet_resource_url(base, target):
    if not isinstance(target, str) or not target.strip() or len(target) > 4096:
        raise ValueError("Broschürenziel fehlt oder ist zu lang")
    parts = urlsplit(urljoin(base, target))
    if parts.scheme not in {"http", "https", "mailto"} or parts.username is not None or parts.password is not None:
        raise ValueError("Nicht unterstütztes Broschürenziel")
    return urlunsplit(parts._replace(path=quote(parts.path, safe="/%:@!$&'()*+,;=-._~")))


def booklet_actions(base, pages):
    observations = []
    for page, entries in enumerate(pages, 1):
        if not isinstance(entries, list):
            raise ValueError("Broschürenaktionen benötigen ihre Zuordnung zur Originalseite")
        for entry in entries:
            action = entry.get("action", {})
            kind = action.get("actionType", "").rsplit(".", 1)[-1]
            if kind == "TAnnoActionOpenURL":
                targets = [action["url"]]
            elif kind == "TAnnoActionPhotoSlide":
                photo = action["photos"]["photo"]
                targets = [row["url"] for row in (photo if isinstance(photo, list) else [photo])]
            else:
                targets = []
            observations.append(
                {
                    "page": page,
                    "kind": kind or "UNRECOGNIZED",
                    "location": entry.get("location"),
                    "targets": [booklet_resource_url(base, target) for target in targets],
                    "supported": bool(targets and entry.get("location")),
                }
            )
    return observations


def booklet_contents(text, address):
    literals = {}
    for match in re.finditer(r"\bbookConfig\.(totalPageCount|normalPath|CreatedTime)\s*=\s*", text):
        value, _ = json.JSONDecoder().raw_decode(text, match.end())
        literals[match[1]] = value
    total = literals.get("totalPageCount")
    if type(total) is not int or not 1 <= total <= capture_count_limit:
        raise ValueError("Broschüre benötigt ihre belegte Seitenzahl")
    path = literals.get("normalPath")
    stamp = literals.get("CreatedTime", "")
    if not isinstance(path, str) or not path.endswith("/") or not isinstance(stamp, str) or stamp and not stamp.isdecimal():
        raise ValueError("Broschüre benötigt ihren belegten Pfad für die Seitenbilder")
    if script_origin(urljoin(address, path)) != script_origin(address):
        raise ValueError("Broschürenseiten gehören nicht zum Originalursprung")
    assignments = list(re.finditer(r"\bvar\s+pageEditor\s*=\s*", text))
    if len(assignments) != 1:
        raise ValueError("Broschüre besitzt keine eindeutige Zuordnung ihrer interaktiven Seitenpositionen")
    editor, _ = json.JSONDecoder().raw_decode(text, assignments[0].end())
    pages = editor.get("pageAnnos") if isinstance(editor, dict) else None
    if not isinstance(pages, list) or len(pages) != total:
        raise ValueError("Broschüre besitzt widersprüchliche Seitenzahlen")
    images = [booklet_resource_url(address, path + f"{n}.jpg" + ("?" + stamp if stamp else "")) for n in range(1, total + 1)]
    return {"pages": total, "page_image_candidates": images, "actions": booklet_actions(address, pages)}
