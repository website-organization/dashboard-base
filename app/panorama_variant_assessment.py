import hashlib
import json

from app.database import database
from app.image_quality_cli import image_quality_call
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_variant_protocol import variant_prompt, variant_result, variant_schema, variant_status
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


def assess_panorama_variant(progress, customer_id, identity, contents):
    for name in ["source", "candidate"]:
        for face in identity[name]["faces"]:
            content = contents.get(face["url"])
            if not isinstance(content, bytes) or hashlib.sha256(content).hexdigest() != face["sha256"]:
                raise MediaUnavailable("Originalwürfel-Vergleich darf keine anderen als seine gebundenen Originalbytes verwenden")
    readings = variant_readings(customer_id, identity)
    digest = inventory_digest(identity)
    for independent in range(2):
        pending = [key for key in readings if len(readings[key]) <= independent]
        while pending:
            keys, images, metadata, size = [], [], [], 0
            while pending and len(keys) < 3:
                key = pending[0]
                source, candidate = identity["source"]["faces"][int(key)], identity["candidate"]["faces"][int(key)]
                pair = [contents[source["url"]], contents[candidate["url"]]]
                if size + sum(map(len, pair)) > 40 * 1024 * 1024:
                    break
                pending.pop(0)
                keys.append(key)
                images.extend(pair)
                metadata.append({"face": key, "source": source, "candidate": candidate})
                size += sum(map(len, pair))
            if not keys:
                raise MediaUnavailable("Originalwürfel-Vergleich überschreitet die begrenzte Referenzgröße")
            progress.verify()
            context = {"source": identity["source"], "candidate": identity["candidate"], "pairs": metadata}
            values = variant_result(image_quality_call(images, variant_prompt + json.dumps(context), variant_schema(keys)), keys)
            for key in keys:
                readings[key].append(values[key])
            progress.verify(lock=True)
            value = {"identity": identity, "readings": readings, "status": variant_status(readings)}
            record = database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_variant_policy))
            if record is None:
                record = WebsiteImageQuality(customer_id=customer_id, source_sha256=digest, policy=panorama_variant_policy)
                database.session.add(record)
            record.assessment, record.sha256 = value, inventory_digest(value)
            database.session.commit()
            progress.save(
                "PANORAMA_QUALITY",
                panorama_variant_assessment={
                    "identity": digest,
                    "status": value["status"],
                    "reviewed": sum(len(values) == 2 for values in readings.values()),
                    "total": 6,
                    "source_scene": identity["source"]["url"],
                    "candidate_scene": identity["candidate"]["url"],
                },
            )
    record = database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_variant_policy))
    return {"identity": digest, "status": variant_status(readings), "assessment_sha256": record.sha256}
