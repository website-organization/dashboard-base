import base64
import re
from datetime import UTC, datetime, timedelta
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.e2e_versions import validate_browser_versions

expected_checks = {
    "preview": {f"{mode}_{name}" for mode in ("desktop", "mobile") for name in ("navigation", "layout", "media", "functions")},
    "accept": {"exact_customer_version_accepted", "accepted_preview_closed"},
    "order": {"confirmed_order_submitted"},
    "domain": {"real_dns_checked"},
    "update": {"actual_portal_update_submitted", "actual_portal_image_uploaded"},
    "reply": {"actual_portal_reply_submitted"},
    "live": {"live_page_desktop_mobile"},
}
update_content_checks = {"uploaded_image_preserved", "job_offer_rendered"}
video_checks = {
    "update": {"actual_portal_video_uploaded"},
    "updated-preview": {"uploaded_video_preserved", "uploaded_video_playable"},
    "updated-live": {"uploaded_video_preserved", "uploaded_video_playable"},
}
expected_checks["updated-preview"] = expected_checks["preview"] | update_content_checks
expected_checks["updated-live"] = expected_checks["live"] | update_content_checks
expected_checks["review"] = set(expected_checks["preview"])
expected_checks["preview"].add("customer_blocked_before_admin")
expected_images = {
    "preview": {"preview-desktop", "preview-mobile"},
    "accept": {"portal-accepted"},
    "order": {"order-requested"},
    "domain": {"domain-dns-verified"},
    "update": {"portal-update-requested"},
    "reply": {"portal-reply-requested"},
    "live": {"live-desktop", "live-mobile"},
}
expected_images["updated-preview"], expected_images["updated-live"] = expected_images["preview"], expected_images["live"]
expected_images["review"] = expected_images["preview"]


def browser_proof(value, task, run_id, *, video_required=False):
    if type(video_required) is not bool:
        raise ValueError("Eindeutige Video-Nachweisanforderung erforderlich")
    checks = expected_checks[task.operation] | (video_checks.get(task.operation, set()) if video_required else set())
    fields = {"id", "runId", "caseId", "operation", "version", "status", "checkedAt", "checks", "images", "error"}
    if not isinstance(value, dict) or set(value) not in (fields, fields | {"software_versions"}):
        raise ValueError("Vollständiger Browsernachweis fehlt")
    if "software_versions" in value:
        validate_browser_versions(value["software_versions"])
    expected = {"id": task.id, "runId": run_id, "caseId": task.case_id, "operation": task.operation, "version": task.version}
    if any(value[key] != entry for key, entry in expected.items()) or type(value["caseId"]) is not int:
        raise ValueError("Browsernachweis gehört zu einem anderen Testschritt")
    try:
        checked = datetime.fromisoformat(value["checkedAt"])
        if not task.created_at - timedelta(seconds=10) <= checked <= min(task.expires_at, datetime.now(UTC) + timedelta(seconds=30)):
            raise ValueError()
    except (TypeError, ValueError):
        raise ValueError("Zeitpunkt des Browsernachweises ist ungültig") from None
    if (
        value["status"] not in {"PASSED", "FAILED"}
        or value["error"] is not None
        and (not isinstance(value["error"], str) or not re.fullmatch(r"[A-Z_]{1,80}", value["error"]))
    ):
        raise ValueError("Ungültiges Browserergebnis")
    if not isinstance(value["checks"], list) or any(not isinstance(entry, str) for entry in value["checks"]):
        raise ValueError("Browserprüfpunkte fehlen")
    if len(value["checks"]) != len(set(value["checks"])) or not set(value["checks"]) <= checks:
        raise ValueError("Browsernachweis enthält fremde Prüfpunkte")
    if value["status"] == "PASSED" and (value["error"] is not None or set(value["checks"]) != checks):
        raise ValueError("Browserprüfung ist nicht vollständig bestanden")
    minimum = 2 if task.operation in {"preview", "review", "updated-preview", "live", "updated-live"} else 1
    if not isinstance(value["images"], list) or not (minimum if value["status"] == "PASSED" else 0) <= len(value["images"]) <= 4:
        raise ValueError("Browser-Screenshots fehlen oder sind zu umfangreich")
    names = set()
    image_names = expected_images[task.operation] | ({"domain-failed"} if value["status"] == "FAILED" and task.operation == "domain" else set())
    for screenshot in value["images"]:
        if not isinstance(screenshot, dict) or set(screenshot) != {"name", "content"}:
            raise ValueError("Screenshot-Nachweis ist ungültig")
        if not isinstance(screenshot["name"], str) or screenshot["name"] not in image_names or screenshot["name"] in names:
            raise ValueError("Screenshot-Kennung ist ungültig")
        names.add(screenshot["name"])
        try:
            content = base64.b64decode(screenshot["content"], validate=True)
            if not 0 < len(content) <= 1024 * 1024:
                raise ValueError()
            with Image.open(BytesIO(content)) as image:
                width = 320 if screenshot["name"].endswith("-mobile") else 1440
                if image.format != "JPEG" or image.width != width or not 600 <= image.height <= 12000:
                    raise ValueError()
                image.verify()
        except (TypeError, ValueError, OSError, UnidentifiedImageError):
            raise ValueError("Screenshot enthält kein begrenztes JPEG") from None
    if value["status"] == "PASSED" and names != expected_images[task.operation]:
        raise ValueError("Browsernachweis enthält nicht alle erwarteten Ansichten")
    return value
