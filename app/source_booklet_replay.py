import math
from datetime import datetime
from urllib.parse import urldefrag

from sqlalchemy import select

from app.database import database
from app.models import WebsiteSourceResource
from app.source_audit_archive import publish_audit_rows
from app.source_audit_requests import original_audit_requests
from app.source_booklet_actions import booklet_targets, confirmed_booklet_actions
from app.source_function_inventory import inventory_digest


def booklet_binding(document, archive, *, policy=3):
    images = {url: archive["resources"].get(url, {}).get("sha256") for url in document["page_image_candidates"]}
    resources = {urldefrag(u)[0] for target in booklet_targets(document) for u in target["urls"]}
    linked = {url: archive["resources"].get(url, {}).get("sha256") for url in resources}
    return inventory_digest({"booklet_navigation": policy, "document": document, "images": images, "actions": linked})


def booklet_replay_archive(progress, requests, identifier, identity, archive, document, runtime):
    addresses = [document["url"], document["config"], *document["page_image_candidates"]]
    addresses.extend(urldefrag(u)[0] for target in booklet_targets(document) for u in target["urls"])
    resource = WebsiteSourceResource
    rows = database.session.scalars(
        select(resource)
        .where(
            resource.build_id == progress.build_id,
            ((resource.source_sha256 == archive["archive_identity"]) & resource.url.in_(addresses)) | (resource.source_sha256 == runtime),
        )
        .order_by(resource.url)
        .execution_options(yield_per=4)
    )
    return publish_audit_rows(requests, identifier, identity, rows)


def confirmed_booklet_zoom(zoom, image, archive, requests):
    if zoom is None:
        return False
    if not isinstance(zoom, dict) or set(zoom) != {"image", "before", "enlarged", "restored"} or zoom["image"] != image:
        raise ValueError("Broschürenzoom gehört nicht zur geprüften Originalseite")
    for key in ("before", "enlarged", "restored"):
        frame = zoom[key]
        if not isinstance(frame, dict) or set(frame) != {"width", "height", "x", "y"}:
            raise ValueError("Zoom-Messung benötigt die Abmessungen des tatsächlich sichtbaren Seitenbildes")
        if any(type(v) not in {int, float} or not math.isfinite(v) or v <= 0 for v in frame.values()):
            raise ValueError("Ungültige Geometrie beim Broschürenzoom")
    digest = archive["resources"].get(image, {}).get("sha256")
    return bool(digest and requests.get(image) == digest) and all(
        zoom["enlarged"][axis] > zoom["before"][axis] * 1.2 and abs(zoom["restored"][axis] / zoom["before"][axis] - 1) < 0.02
        for axis in ("width", "height")
    )


def booklet_navigation(view, document, archive, current, checked_at):
    result = view.get("booklet")
    if not isinstance(result, dict) or set(result) != {"spreads", "returned_to", "issue", "actions", "zoom", "zoom_issue"}:
        raise ValueError("Originalbroschüre benötigt den Bediennachweis des Browsers")
    spreads = result["spreads"]
    total = document["pages"]
    if not isinstance(spreads, list) or len(spreads) > total:
        raise ValueError("Originalbroschüre benötigt eine begrenzte Folge besuchter Seiten")
    observed = original_audit_requests(view["requests"])
    requests = {row["url"]: row["sha256"] for row in observed if row["status"] == "ARCHIVED" and row["method"] == "GET"}
    start = datetime.fromisoformat(current["expires_at"]).timestamp() - 900
    previous_time = int(start * 1000) - 1
    next_page = 1
    for spread in spreads:
        first, last, at = spread["first"], spread["last"], spread["at"]
        if any(type(value) is not int for value in (first, last, at)):
            raise ValueError("Ungültige Seitenangabe der Originalbroschüre")
        if not previous_time <= at <= int(checked_at.timestamp() * 1000) or first != next_page or not first <= last <= total:
            raise ValueError("Seitenfolge der Originalbroschüre gehört nicht zur beobachteten Bedienung")
        if spread["label"] != (str(first) if first == last else f"{first}-{last}") + f"/{total}":
            raise ValueError("Anzeige der Originalbroschüre widerspricht der erfassten Seitenfolge")
        for url in document["page_image_candidates"][first - 1 : last]:
            expected = archive["resources"].get(url, {}).get("sha256")
            if not expected or requests.get(url) != expected:
                raise ValueError("Seitenbild der Originalbroschüre wurde nicht aus der bestätigten Quelle geladen")
        previous_time, next_page = at, last + 1
    returned = result["returned_to"]
    issue = result["issue"]
    if issue is not None and (not isinstance(issue, str) or not 1 <= len(issue) <= 400):
        raise ValueError("Unvollständiger Blätternachweis benötigt einen konkreten Grund")
    complete = next_page == total + 1 and issue is None and (len(spreads) == 1 or len(spreads) > 1 and returned == spreads[-2]["label"])
    actions = confirmed_booklet_actions(view, document, archive, int(start * 1000) - 1, int(checked_at.timestamp() * 1000))
    zoom_issue = result["zoom_issue"]
    if zoom_issue is not None and (not isinstance(zoom_issue, str) or not 1 <= len(zoom_issue) <= 400):
        raise ValueError("Ungültiger Fehlernachweis beim Vergrößern der Originalbroschüre")
    if (result["zoom"] is None) != (zoom_issue is not None):
        raise ValueError("Broschürenzoom benötigt entweder Messwerte oder den beobachteten Fehler")
    zoom = confirmed_booklet_zoom(result["zoom"], document["page_image_candidates"][min(4, total) - 1], archive, requests)
    return {
        "zoom_verified": zoom and result["zoom_issue"] is None,
        "width": view["width"],
        "pages_reached": next_page - 1,
        "navigation_verified": complete,
        **result,
        "actions": actions,
    }
