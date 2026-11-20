import hashlib
import re

from app.database import database
from app.image_quality_cache import image_quality_policy, selected_image
from app.models import WebsiteImageQuality
from app.panorama_authentic_reference import original_panorama_reference
from app.panorama_projection import panorama_original_faces, panorama_projection_policy
from app.panorama_quality_output import panorama_output_assessment, panorama_output_policy, panorama_output_receipt
from app.panorama_quality_readings import panorama_quality_policy, panorama_readings, source_panorama_assessment
from app.panorama_reference_cache import original_panorama_record
from app.panorama_restoration_coordinates import panorama_restoration_coordinates
from app.source_function_inventory import inventory_digest


def panorama_planning_evidence(customer_id, review):
    source = review["source"]
    library = {entry["url"]: entry for entry in review.get("media_library", [])}
    for page in source.get("pages", []):
        for tour in page.get("panoramas", []):
            for scene in tour.get("scenes", []):
                if any(library.get(url, {}).get("panorama_quality", {}).get("authentic_variant") for url in scene["faces"]):
                    original_panorama_reference(customer_id, source, scene, list(library.values()), 16)
    result = {}
    for url, geometry in panorama_original_faces(source).items():
        entry = library.get(url)
        if not entry or entry.get("quality") != "ORIGINAL_PROJECTION":
            raise ValueError("Nachbauplanung benötigt jede tatsächlich vorbereitete Panorama-Fläche")
        receipt = entry.get("panorama_quality", {})
        if not isinstance(receipt, dict) or any(
            not isinstance(receipt.get(key), str) or not re.fullmatch(r"[a-f0-9]{64}", receipt[key]) for key in ["identity", "assessment_sha256"]
        ):
            raise ValueError("Nachbauplanung benötigt eindeutige eigene Panorama-Prüfreferenzen")
        row = database.session.get(WebsiteImageQuality, (customer_id, receipt.get("identity"), panorama_output_policy))
        if row is None or not isinstance(row.assessment, dict) or not isinstance(row.assessment.get("identity"), dict):
            raise ValueError("Nachbauplanung benötigt die eigene tatsächliche Panorama-Ausgabeprüfung")
        identity = row.assessment["identity"]
        fields = {"version", "original_sha256", "selected_sha256", "source_readings", "geometry", "projection_policy", "output_sha256", "size"}
        if set(identity) != fields or type(identity["version"]) is not int or identity["version"] != 1:
            raise ValueError("Nachbauplanung benötigt den vollständigen aktuellen Panorama-Ausgabevertrag")
        actual = panorama_output_receipt(customer_id, identity)
        if (
            actual != {key: receipt.get(key) for key in ["identity", "assessment_sha256"]}
            or identity.get("output_sha256") != entry["sha256"]
            or identity.get("size") != [entry["width"], entry["height"]]
            or identity.get("projection_policy") != panorama_projection_policy
        ):
            raise ValueError("Nachbauplan besitzt einen veränderten oder nicht zu seiner tatsächlichen Panorama-Datei passenden Schärfenachweis")
        original = original_panorama_record(customer_id, entry["source_sha256"], geometry["size"])
        if original is None:
            raise ValueError("Nachbauplanung benötigt die eigene unveränderte Panorama-Originalreferenz")
        original_readings = panorama_readings(customer_id, {"source_sha256": original.sha256, "size": [geometry["size"]] * 2})
        if len(original_readings) != 2:
            raise ValueError("Nachbauplanung benötigt beide tatsächlich durchgeführten Original-Schärfeprüfungen")
        effective = original_panorama_record(customer_id, identity["original_sha256"], identity["geometry"]["size"])
        if effective is None:
            raise ValueError("Nachbauplanung benötigt die tatsächlich gewählte ursprüngliche Bildreferenz")
        readings = panorama_readings(customer_id, {"source_sha256": effective.sha256, "size": [identity["geometry"]["size"]] * 2})
        grade = source_panorama_assessment(readings)
        if identity["source_readings"] != inventory_digest(readings):
            raise ValueError("Nachbauplanung darf keine anderen ursprünglichen Bildlesungen zuordnen")
        if "authentic_variant" not in receipt and (effective.sha256 != original.sha256 or identity["geometry"] != geometry):
            raise ValueError("Nachbauplanung darf keine andere Originalszene oder Würfelgeometrie unterschieben")
        restoration = coordinates = None
        if identity["selected_sha256"] != effective.sha256:
            restored = database.session.get(WebsiteImageQuality, (customer_id, effective.sha256, image_quality_policy))
            if restored is None:
                raise ValueError("Nachbauplanung besitzt keinen eigenen geprüften Restaurierungsnachweis")
            _, content, _ = selected_image(restored, effective.content)
            if hashlib.sha256(content).hexdigest() != identity["selected_sha256"]:
                raise ValueError("Nachbauplanung besitzt eine andere restaurierte Bilddatei")
            restoration = restored.assessment
            coordinates = panorama_restoration_coordinates(restored, effective.content)
        elif grade["decision"] == "RESTORE":
            raise ValueError("Erforderliche Panorama-Restaurierung ist im Nachbauplan noch nicht umgesetzt")
        _, output_quality = panorama_output_assessment(customer_id, identity)
        result[url] = {
            "source_policy": panorama_quality_policy,
            "original_readings": original_readings,
            "selected_original_sha256": effective.sha256,
            "selected_original_readings": readings,
            "output_policy": panorama_output_policy,
            "output_quality": output_quality,
            "projection": {
                "policy": panorama_projection_policy,
                "original_geometry": geometry,
                "selected_geometry": identity["geometry"],
                "selected_sha256": identity["selected_sha256"],
                "output_sha256": identity["output_sha256"],
                "output_size": identity["size"],
                "output_face_degrees": 90,
                "renderer_tile_scale": 1,
            },
            "receipt": receipt,
            "restoration": restoration,
            **({"restoration_coordinates": coordinates} if coordinates else {}),
        }
    return result
