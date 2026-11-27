from app.database import database
from app.image_quality_protocol import quality_result
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_function_inventory import inventory_digest

panorama_output_policy = 1012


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
