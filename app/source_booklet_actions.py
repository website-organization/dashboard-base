import math
from urllib.parse import urldefrag, urlsplit

from app.source_audit_requests import original_audit_requests


def indexed_booklet_targets(document):
    result = []
    for index, action in enumerate(document["actions"]):
        if not action["supported"]:
            continue
        location = action["location"]
        try:
            x, y, width, height = (float(location[k]) for k in ("x", "y", "width", "height"))
        except (KeyError, ValueError, TypeError):
            continue
        point = [x + width / 2, y + height / 2]
        if width <= 0 or height <= 0 or not all(math.isfinite(v) and 0 <= v <= 1 for v in point):
            continue
        kind = {"TAnnoActionPhotoSlide": "PHOTO", "TAnnoActionOpenURL": "LINK"}.get(action["kind"])
        if kind and action["targets"]:
            result.append((index, {"page": action["page"], "point": point, "kind": kind, "urls": action["targets"]}))
    return result


def booklet_targets(document):
    return [target for _, target in indexed_booklet_targets(document)]


def booklet_runtime_variants(document, views):
    stamps = {urlsplit(u).query for u in document["page_image_candidates"]}
    if len(stamps) != 1 or not (stamp := stamps.pop()).isdecimal():
        return set()
    photo_urls = {u for target in booklet_targets(document) if target["kind"] == "PHOTO" for u in target["urls"] if not urlsplit(u).query}
    variants = {urlsplit(u)._replace(query=stamp).geturl() for u in photo_urls}
    missed = {r["url"] for view, _ in views for r in original_audit_requests(view["requests"]) if r["status"] == "MISSING" and r["method"] == "GET"}
    return variants if variants & missed else set()


def confirmed_booklet_actions(view, document, archive, issued, finished):
    targets = indexed_booklet_targets(document)
    observed = view["booklet"]["actions"]
    if not isinstance(observed, list) or len(observed) > len(targets):
        raise ValueError("Ungültige Anzahl beobachteter Broschürenaktionen")
    recorded = original_audit_requests(view["requests"])
    requests = {row["url"]: row["sha256"] for row in recorded if row["status"] == "ARCHIVED" and row["method"] == "GET"}
    seen, results = set(), []
    for row in observed:
        if not isinstance(row, dict) or set(row) != {"index", "at", "targets", "closed", "issue"}:
            raise ValueError("Originalbroschüre benötigt einen vollständigen Aktionsnachweis")
        index = row["index"]
        if type(index) is not int or not 0 <= index < len(targets) or index in seen:
            raise ValueError("Beobachtete Broschürenaktion besitzt keine eindeutige Originalposition")
        seen.add(index)
        original_index, target = targets[index]
        urls = row["targets"]
        issue = row["issue"]
        if type(row["at"]) is not int or not issued <= row["at"] <= finished or type(row["closed"]) is not bool:
            raise ValueError("Beobachtete Broschürenaktion gehört nicht zum Browserauftrag")
        if issue is not None and (not isinstance(issue, str) or not 1 <= len(issue) <= 400):
            raise ValueError("Unbestätigte Broschürenaktion benötigt einen konkreten Grund")
        if not isinstance(urls, list) or len(urls) > len(target["urls"]) or any(not isinstance(u, str) or len(u) > 4096 for u in urls):
            raise ValueError("Beobachtete Broschürenaktion benötigt begrenzte Originalziele")
        verified = len(urls) == len(target["urls"]) and issue is None and (target["kind"] != "PHOTO" or row["closed"])
        for expected, actual in zip(target["urls"], urls, strict=False):
            address = urldefrag(expected)[0]
            if target["kind"] == "PHOTO" and not urlsplit(expected).query:
                matches = urlsplit(actual)._replace(query="") == urlsplit(expected)
            else:
                matches = expected == actual
            if not matches:
                raise ValueError("Beobachtete Broschürenaktion gehört zu einem anderen Originalziel")
            if urlsplit(address).scheme != "mailto":
                digest = archive["resources"].get(address, {}).get("sha256")
                verified = verified and bool(digest and requests.get(urldefrag(actual)[0]) == digest)
        results.append({**row, "index": original_index, "page": target["page"], "kind": target["kind"], "verified": verified})
    return results
