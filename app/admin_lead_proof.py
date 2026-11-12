import base64
import re
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image

from app.admin_lead_labels import lead_checks
from app.admin_lead_steps import validate_lead_steps
from app.e2e_versions import validate_browser_versions

lead_images = {"lead-desktop", "lead-mobile", "lead-admin"}


def validate_lead_proof(value, state, identifier):
    fields = {"id", "jobId", "status", "checkedAt", "checks", "images", "error"}
    if (
        not isinstance(value, dict)
        or not fields <= set(value) <= fields | {"steps", "software_versions"}
        or value["id"] != state["task_id"]
        or value["jobId"] != identifier
    ):
        raise ValueError("Browserbericht gehört nicht zum eigenen Testlauf")
    if type(value["jobId"]) is not int or value["status"] not in {"PASSED", "FAILED"}:
        raise ValueError("Browserbericht hat einen ungültigen Status")
    checked = datetime.fromisoformat(value["checkedAt"])
    expires = datetime.fromisoformat(state["expires_at"])
    if not checked <= min(expires, datetime.now(UTC)) or checked.timestamp() < expires.timestamp() - 300:
        raise ValueError("Browserbericht hat einen ungültigen Zeitpunkt")
    checks = value["checks"]
    if not isinstance(checks, list) or any(not isinstance(entry, str) or entry not in lead_checks for entry in checks):
        raise ValueError("Browserbericht enthält fremde Prüfungen")
    if len(checks) != len(set(checks)):
        raise ValueError("Browserbericht enthält doppelte Prüfungen")
    validate_lead_steps(value)
    if "software_versions" in value:
        validate_browser_versions(value["software_versions"])
    error = value["error"]
    if error is not None and (not isinstance(error, str) or not re.fullmatch(r"[A-Z_]{1,80}", error)):
        raise ValueError("Browserfehler enthält unerlaubte Angaben")
    images = value["images"]
    if not isinstance(images, list) or len(images) > 3:
        raise ValueError("Browserbericht enthält zu viele Bilder")
    names = set()
    for image in images:
        if not isinstance(image, dict) or set(image) != {"name", "content"} or not isinstance(image["name"], str):
            raise ValueError("Browserbild ist ungültig")
        name = image["name"]
        if name not in lead_images or name in names:
            raise ValueError("Browserbild gehört zu einem anderen Test")
        names.add(name)
        content = base64.b64decode(image["content"], validate=True)
        if not 0 < len(content) <= 1024 * 1024:
            raise ValueError("Browserbild überschreitet das Größenlimit")
        with Image.open(BytesIO(content)) as document:
            if document.format != "JPEG" or document.width != (320 if name == "lead-mobile" else 1440) or not 600 <= document.height <= 12000:
                raise ValueError("Browserbild hat eine ungültige Auflösung")
            document.verify()
    if value["status"] == "PASSED" and (set(checks) != set(lead_checks) or names != lead_images or error is not None):
        raise ValueError("Erfolgreicher Browserbericht ist unvollständig")
    return value
