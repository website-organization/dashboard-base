import hashlib

from app.database import database
from app.image_quality_cache import assess_images, image_dimensions, image_quality_policy, selected_image, store_image_assessment
from app.image_quality_protocol import quality_result
from app.media_formats import verified_image
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_projection import panorama_projection_policy, project_original_face
from app.source_function_inventory import inventory_digest

panorama_output_policy = 1012


def panorama_output(progress, customer_id, entry, geometry, assessment, readings):
    original = entry["content"]
    content = original
    if assessment["decision"] == "RESTORE":
        previous = database.session.get(WebsiteImageQuality, (customer_id, entry["source_sha256"], image_quality_policy))
        if previous is not None:
            if not isinstance(previous.assessment, dict) or previous.assessment.get("decision") != "RESTORE":
                raise MediaUnavailable("Vorhandene Bildbewertung bestätigt die erforderliche Panorama-Restaurierung nicht")
            record = assess_images(progress, [entry])[entry["source_sha256"]]
        else:
            record = store_image_assessment(progress, customer_id, entry, assessment)
        _, content, size = selected_image(record, original)
        if size[0] != size[1]:
            raise MediaUnavailable("Restaurierte Panoramafläche benötigt unveränderte quadratische Geometrie")
    extension, mime, content = verified_image(content)
    metadata = {
        "extension": extension,
        "content_type": mime,
        "source_sha256": entry["source_sha256"],
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    metadata, projected = project_original_face(metadata, content, {**geometry, "size": image_dimensions(content)[0]})
    identity = {
        "version": 1,
        "original_sha256": entry["source_sha256"],
        "selected_sha256": hashlib.sha256(content).hexdigest(),
        "source_readings": inventory_digest(readings),
        "geometry": geometry,
        "projection_policy": panorama_projection_policy,
        "output_sha256": metadata["sha256"],
        "size": list(image_dimensions(projected)),
    }
    return {"metadata": metadata, "content": projected, "identity": identity}


def panorama_output_assessment(customer_id, identity):
    digest = inventory_digest(identity)
    record = database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_output_policy))
    if record is None:
        raise MediaUnavailable("Unabhängige Panorama-Ausgabeprüfung fehlt")
    value = record.assessment
    if (
        not isinstance(value, dict)
        or set(value) != {"identity", "quality"}
        or value["identity"] != identity
        or record.content is not None
        or record.sha256 != inventory_digest(value)
    ):
        raise MediaUnavailable("Panorama-Ausgabeprüfung gehört nicht zu den tatsächlichen ursprünglichen und fertigen Bildbytes")
    quality = quality_result({"images": {identity["output_sha256"]: value["quality"]}}, [identity["output_sha256"]])[0]
    return record, quality


def panorama_output_receipt(customer_id, identity):
    record, quality = panorama_output_assessment(customer_id, identity)
    if quality["decision"] != "KEEP":
        reasons = {
            "AUTHENTIC_REQUIRED": "Technische Panorama-Details benötigen eine scharfe authentische Originalreferenz",
            "REBUILD": "Technische Panorama-Details benötigen eine unabhängig faktengeprüfte Rekonstruktion",
            "NATIVE_SIZE": "Die bestätigte Originalgröße allein genügt nicht für die Zoomfunktion des Rundgangs",
            "RESTORE": "Die fotografische Panoramafläche benötigt eine originalgetreue scharfe Restaurierung",
        }
        if quality["decision"] in reasons:
            raise MediaUnavailable(reasons[quality["decision"]])
        raise MediaUnavailable("Fertige Panoramafläche ist nicht unabhängig als ausreichend scharf für den Rundgang bestätigt")
    return {"identity": inventory_digest(identity), "assessment_sha256": record.sha256}
