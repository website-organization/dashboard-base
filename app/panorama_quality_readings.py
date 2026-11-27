from app.database import database
from app.image_quality_protocol import quality_result
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_function_inventory import inventory_digest

panorama_quality_policy = 1011


def panorama_readings(customer_id, entry):
    record = database.session.get(WebsiteImageQuality, (customer_id, entry["source_sha256"], panorama_quality_policy))
    if record is None:
        return []
    value = record.assessment
    if (
        not isinstance(value, dict)
        or set(value) != {"version", "size", "readings"}
        or type(value["version"]) is not int
        or value["version"] != 1
        or value["size"] != list(entry["size"])
        or not isinstance(value["readings"], list)
        or not 1 <= len(value["readings"]) <= 2
        or record.content is not None
        or record.sha256 != inventory_digest(value)
    ):
        raise MediaUnavailable("Gespeicherte Panorama-Bildprüfung ist unvollständig oder verändert")
    for reading in value["readings"]:
        quality_result({"images": {entry["source_sha256"]: reading}}, [entry["source_sha256"]])
    return list(value["readings"])


def source_panorama_assessment(readings):
    if len(readings) != 2:
        raise MediaUnavailable("Zwei unabhängige Panorama-Bildprüfungen fehlen")
    decisions = {value["decision"] for value in readings}
    kinds = {value["kind"] for value in readings}
    photographic = kinds <= {"PHOTO", "PORTRAIT", "BANNER", "OTHER"}
    if len(kinds) > 1 and not photographic:
        raise MediaUnavailable("Unabhängige Prüfungen widersprechen sich über relevante technische Panorama-Details")
    if decisions == {"KEEP"}:
        return dict(readings[0])
    if photographic and decisions <= {"KEEP", "RESTORE"}:
        return {"decision": "RESTORE", "kind": "PHOTO"}
    raise MediaUnavailable("Originale Panorama-Details sind nicht unabhängig als scharf oder originalgetreu restaurierbar bestätigt")
