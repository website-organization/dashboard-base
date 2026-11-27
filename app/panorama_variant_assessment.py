from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_variant_protocol import variant_result, variant_status
from app.source_function_inventory import inventory_digest

panorama_variant_policy = 1010


def variant_readings(customer_id, identity):
    record = database.session.get(WebsiteImageQuality, (customer_id, inventory_digest(identity), panorama_variant_policy))
    if record is None:
        return {str(index): [] for index in range(6)}
    value = record.assessment
    if (
        not isinstance(value, dict)
        or set(value) != {"identity", "readings", "status"}
        or value["identity"] != identity
        or record.content is not None
        or record.sha256 != inventory_digest(value)
        or not isinstance(value["readings"], dict)
        or set(value["readings"]) != {str(index) for index in range(6)}
    ):
        raise MediaUnavailable("Gespeicherte Originalwürfel-Prüfung gehört nicht zu ihren tatsächlichen Originalreferenzen")
    for key, readings in value["readings"].items():
        if not isinstance(readings, list) or len(readings) > 2:
            raise MediaUnavailable("Originalwürfel-Prüfung benötigt zwei unabhängig gebundene Lesungen")
        for reading in readings:
            variant_result({"faces": {key: reading}}, [key])
    if value["status"] != variant_status(value["readings"]):
        raise MediaUnavailable("Originalwürfel-Freigabe widerspricht ihren tatsächlichen unabhängigen Prüfungen")
    return {key: list(values) for key, values in value["readings"].items()}
