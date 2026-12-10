import hashlib
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from io import BytesIO

from flask import current_app
from PIL import Image

from app.source_catalog_contract import catalog_controls
from app.source_catalog_observations import validate_original_catalog_observation
from app.source_interaction_observations import validate_interaction_observation
from app.source_lightbox_observations import original_lightbox_controls, validate_original_lightbox_observation
from app.source_panorama_observations import validate_original_panorama_observation
from app.source_slider_observations import requires_slider_observation, validate_original_slider_observation


class OriginalRenderFailure(ValueError):
    pass


def audit_screenshot(directory, current, width, image, checked_at, height=1000, full_width=None):
    full_width = width if full_width is None else full_width
    if type(full_width) is not int or not width <= full_width <= 24000:
        raise ValueError("Originalansicht benötigt eine begrenzte tatsächliche Vollseitenbreite")
    if not isinstance(image, dict) or set(image) != {"file", "sha256", "bytes"}:
        raise ValueError("Originalansicht benötigt ein vollständiges Browserbild")
    pattern = re.escape(current["id"]) + "-" + str(width) + r"-[0-9]{3}\.jpg"
    if not isinstance(image["file"], str) or not re.fullmatch(pattern, image["file"]):
        raise ValueError("Originalansicht gehört nicht zum eigenen Browserauftrag")
    descriptor = os.open(directory / image["file"], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"]:
            raise ValueError("Originalansicht benötigt eine eigene reguläre Browserdatei")
        if stat.S_IMODE(attributes.st_mode) != 0o640 or type(image["bytes"]) is not int or attributes.st_size != image["bytes"]:
            raise ValueError("Originalansicht besitzt unpassende Zugriffsrechte oder Größe")
        if not 0 < attributes.st_size <= 4194304:
            raise ValueError("Originalansicht überschreitet ihre Bildgrenze")
        modified = datetime.fromtimestamp(attributes.st_mtime, UTC)
        issued = datetime.fromisoformat(current["expires_at"]) - timedelta(minutes=15)
        if not issued - timedelta(seconds=1) <= modified <= checked_at + timedelta(seconds=1):
            raise ValueError("Originalansicht gehört nicht zur Laufzeit des Browserauftrags")
        content = source.read(4194305)
    if len(content) != image["bytes"] or hashlib.sha256(content).hexdigest() != image["sha256"]:
        raise ValueError("Originalansicht wurde seit der Aufnahme verändert")
    with Image.open(BytesIO(content)) as picture:
        if picture.format != "JPEG" or picture.mode != "RGB" or picture.size != (full_width, height) or not 1000 <= height <= 24000:
            raise ValueError("Originalansicht besitzt keine passende tatsächliche Desktop- oder Mobilfläche")
        picture.verify()
    return content


def original_audit_receipt(proof, current, build_id, digest, archive, page, responses):
    fields = {
        "id",
        "build_id",
        "page_index",
        "source_sha256",
        "manifest_sha256",
        "document_sha256",
        "checked_at",
        "status",
        "views",
        "error",
        "diagnostic",
    }
    if not isinstance(proof, dict) or set(proof) != fields:
        raise ValueError("Vollständiger Originalbrowser-Nachweis fehlt")
    identity = {
        "id": current["id"],
        "build_id": build_id,
        "page_index": current["page_index"],
        "source_sha256": digest,
        "manifest_sha256": archive["sha256"],
        "document_sha256": page["document_sha256"],
    }
    if any(proof[key] != value for key, value in identity.items()) or type(proof["build_id"]) is not int or type(proof["page_index"]) is not int:
        raise ValueError("Originalbrowser-Nachweis gehört nicht zum aktuellen eigenen Originalbestand")
    checked_at = datetime.fromisoformat(proof["checked_at"]) if isinstance(proof["checked_at"], str) else None
    expires = datetime.fromisoformat(current["expires_at"])
    if not checked_at or checked_at.tzinfo is None or not expires - timedelta(minutes=15) <= checked_at <= min(expires, datetime.now(UTC)):
        raise ValueError("Originalbrowser-Nachweis gehört nicht zur gültigen Auftragslaufzeit")
    if proof["status"] == "FAILED":
        error = proof["error"]
        if not isinstance(error, str) or not re.fullmatch(r"ORIGINAL_[A-Z_]{1,60}", error):
            raise ValueError("Originalbrowser meldet keinen eindeutigen begrenzten Fehler")
        diagnostic = proof["diagnostic"]
        if not isinstance(diagnostic, str) or len(diagnostic) > 2000:
            raise ValueError("Originalbrowser meldet keine begrenzte konkrete Fehlerursache")
        raise OriginalRenderFailure("Originalseite konnte nicht zuverlässig gerendert werden: " + error + "; " + " ".join(diagnostic.split()))
    if proof["status"] != "CAPTURED" or proof["error"] is not None or proof["diagnostic"] is not None:
        raise ValueError("Originalbrowser hat keine vollständigen Ansichten erfasst")
    if not isinstance(proof["views"], list) or len(proof["views"]) != 2:
        raise ValueError("Originalbrowser hat keine vollständigen Ansichten erfasst")
    results = []
    for view, width in zip(proof["views"], [1440, 390], strict=True):
        required = {"width", "document", "requests", "errors", "screenshot"}
        optional = {"panorama", "slider", "lightbox", "catalog", "full_height", "full_width", "interactions"}
        if page.get("booklet_viewer"):
            optional.add("booklet")
        if page.get("model_viewer"):
            optional.add("model")
        if page.get("map_viewer"):
            optional.add("map_menus")
        if not isinstance(view, dict) or not required <= set(view) <= required | optional or type(view["width"]) is not int:
            raise ValueError("Originalbrowser benötigt vollständige eindeutig zugeordnete Ansichten")
        if not any(page.get(key) for key in ("booklet_viewer", "model_viewer", "map_viewer")):
            validate_interaction_observation(view, page)
        if view["width"] != width:
            raise ValueError("Originalbrowser hat Desktop oder Mobil nicht erfasst")
        intent_only = page.get("intent_capture") is True
        if intent_only and view.get("interactions", {}).get("policy") != 2:
            raise ValueError("Funktionsabsichten benötigen den ausdrücklich beauftragten Erfassungsumfang")
        if not intent_only and view.get("interactions", {}).get("policy") == 2:
            raise ValueError("Eine Funktionsabsicht ersetzt keinen beauftragten Ausführungsnachweis")
        if not intent_only and (
            catalog_controls(page)
            or "catalog" in view
            or any(entry.get("method") == "POST" and entry.get("status") == "ARCHIVED" for entry in view["requests"])
        ):
            start = int((expires - timedelta(minutes=15)).timestamp() * 1000)
            validate_original_catalog_observation(view.get("catalog"), view["requests"], page, start, int(checked_at.timestamp() * 1000))
        if not intent_only and (requires_slider_observation(page) or "slider" in view):
            start = int((expires - timedelta(minutes=15)).timestamp() * 1000)
            validate_original_slider_observation(view.get("slider"), view["requests"], start, int(checked_at.timestamp() * 1000))
        if not intent_only and (original_lightbox_controls(page) or "lightbox" in view):
            start = int((expires - timedelta(minutes=15)).timestamp() * 1000)
            validate_original_lightbox_observation(view.get("lightbox"), view["requests"], page, start, int(checked_at.timestamp() * 1000))
        if not intent_only and (page.get("panoramas") or "panorama" in view):
            observation = validate_original_panorama_observation(view.get("panorama"), width)
            start = int((expires - timedelta(minutes=15)).timestamp() * 1000)
            if not start <= observation["events"][0]["at"] <= observation["events"][-1]["at"] <= int(checked_at.timestamp() * 1000):
                raise ValueError("Original-Panorama-Bedienung gehört nicht zur tatsächlichen Laufzeit des Browserauftrags")
        image = audit_screenshot(responses, current, width, view["screenshot"], checked_at, view.get("full_height", 1000), view.get("full_width"))
        results.append((view, image))
    return results
