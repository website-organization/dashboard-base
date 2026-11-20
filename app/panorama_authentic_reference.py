import re
from io import BytesIO

from PIL import Image

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_projection import panorama_projection_policy
from app.panorama_quality_output import panorama_output_receipt
from app.panorama_quality_readings import panorama_readings
from app.panorama_reference_cache import original_panorama_faces, original_panorama_record
from app.panorama_variant_assessment import panorama_variant_policy, variant_readings
from app.panorama_variant_identity import panorama_variant_identity
from app.panorama_variant_protocol import variant_status
from app.source_function_inventory import inventory_digest


def original_panorama_reference(customer_id, source, scene, library, maximum_size=512):
    prepared = {entry["url"]: entry for entry in library}
    if any(url not in prepared for url in scene["faces"]):
        raise MediaUnavailable("Originalwürfel benötigt jede zugehörige vorbereitete Fläche")
    if any(not isinstance(prepared[url].get("panorama_quality", {}), dict) for url in scene["faces"]):
        raise MediaUnavailable("Rundgangsfläche besitzt einen ungültigen Qualitätsnachweis")
    receipts = [prepared[url].get("panorama_quality", {}).get("authentic_variant") for url in scene["faces"]]
    if not any(receipts):
        return original_panorama_faces(customer_id, scene, library, maximum_size), scene["tile_scale"]
    if any(not isinstance(receipt, dict) or set(receipt) != {"identity", "assessment_sha256", "face"} for receipt in receipts):
        raise MediaUnavailable("Authentischer Ersatz benötigt seinen vollständigen unveränderten Originalwürfel-Nachweis")
    if any(
        not isinstance(value[key], str) or not re.fullmatch(r"[a-f0-9]{64}", value[key])
        for value in receipts
        for key in ["identity", "assessment_sha256"]
    ):
        raise MediaUnavailable("Authentischer Originalwürfel benötigt eindeutige unveränderte Prüfreferenzen")
    first = receipts[0]
    if any(
        value["identity"] != first["identity"]
        or value["assessment_sha256"] != first["assessment_sha256"]
        or type(value["face"]) is not int
        or value["face"] != index
        for index, value in enumerate(receipts)
    ):
        raise MediaUnavailable("Authentischer Rundgang darf keine unterschiedlichen Würfel oder Flächenrichtungen vermischen")
    record = database.session.get(WebsiteImageQuality, (customer_id, first["identity"], panorama_variant_policy))
    value = record.assessment if record else None
    if not isinstance(value, dict) or not isinstance(value.get("identity"), dict) or record.sha256 != first["assessment_sha256"]:
        raise MediaUnavailable("Authentischer Originalwürfel-Nachweis fehlt oder wurde verändert")
    proposal = {}
    for name in ["source", "candidate"]:
        group = value["identity"].get(name, {})
        if not isinstance(group, dict) or not isinstance(group.get("faces"), list) or len(group["faces"]) != 6:
            raise MediaUnavailable("Originalwürfel-Nachweis benötigt seine vollständigen ursprünglichen Flächengruppen")
        proposal[name] = {**group, "faces": [entry["url"] for entry in group.get("faces", [])]}
        proposal[name].pop("quality_readings", None)
    identity, _ = panorama_variant_identity(customer_id, source, proposal, prepared)
    if inventory_digest(identity) != first["identity"] or variant_status(variant_readings(customer_id, identity)) != "APPROVED":
        raise MediaUnavailable("Authentischer Würfel ist nicht vollständig für seinen aktuellen Originalbestand bestätigt")
    original = identity["source"]
    if (
        [item["url"] for item in original["faces"]] != scene["faces"]
        or original["size"] != scene["face_size"]
        or original["scale"] != scene["tile_scale"]
        or original["url"] != scene["url"]
    ):
        raise MediaUnavailable("Authentischer Würfel-Nachweis gehört zu einer anderen Originalszene")
    candidate, faces = identity["candidate"], []
    for index, url in enumerate(scene["faces"]):
        entry, selected = prepared[url], candidate["faces"][index]
        source_record = original_panorama_record(customer_id, selected["sha256"], candidate["size"])
        if source_record is None:
            raise MediaUnavailable("Authentische größere Originalreferenz fehlt oder wurde verändert")
        quality = panorama_readings(customer_id, {"source_sha256": selected["sha256"], "size": [candidate["size"]] * 2})
        expected = {
            "version": 1,
            "original_sha256": selected["sha256"],
            "selected_sha256": selected["sha256"],
            "source_readings": inventory_digest(quality),
            "geometry": {"size": candidate["size"], "scale": candidate["scale"]},
            "projection_policy": panorama_projection_policy,
            "output_sha256": entry["sha256"],
            "size": [entry["width"], entry["height"]],
        }
        receipt = panorama_output_receipt(customer_id, expected)
        actual = {key: entry["panorama_quality"].get(key) for key in ["identity", "assessment_sha256"]}
        if receipt != actual:
            raise MediaUnavailable("Authentische Rundgangsfläche besitzt keinen eigenen gebundenen Schärfenachweis")
        with Image.open(BytesIO(source_record.content)) as image:
            image = image.convert("RGB")
            image.thumbnail((maximum_size, maximum_size), Image.Resampling.LANCZOS)
            faces.append(image)
    return faces, candidate["scale"]
