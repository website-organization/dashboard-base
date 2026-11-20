from app.database import database
from app.image_quality_cli import image_quality_call
from app.image_quality_prompt import original_image_quality_prompt
from app.image_quality_protocol import quality_result, quality_schema
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_function_inventory import inventory_digest

panorama_quality_policy = 1008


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


def read_panorama_sources(progress, customer_id, entries, publish):
    readings = {digest: panorama_readings(customer_id, entry) for digest, entry in entries.items()}
    publish(readings)
    for index in range(2):
        pending = [entry for digest, entry in entries.items() if len(readings[digest]) <= index]
        while pending:
            batch, size = [], 0
            while pending and len(batch) < 8 and size + len(pending[0]["content"]) <= 40 * 1024 * 1024:
                entry = pending.pop(0)
                batch.append(entry)
                size += len(entry["content"])
            if not batch:
                raise MediaUnavailable("Panorama-Bildprüfung überschreitet die begrenzte Referenzgröße")
            digests = [entry["source_sha256"] for entry in batch]
            metadata = [{"source_sha256": entry["source_sha256"], "width": entry["size"][0], "height": entry["size"][1]} for entry in batch]
            prompt = original_image_quality_prompt(metadata) + (
                " These are authentic cube faces of a virtual room tour. Cube perspective is intentional, not image distortion. "
                "Room photographs are PHOTO; relevant device labels and technical detail still require TECHNICAL classification. "
                "The viewer permits zoom, so native-size restrictions alone cannot approve a blurry cube face."
            )
            progress.verify()
            values = quality_result(image_quality_call([entry["content"] for entry in batch], prompt, quality_schema(digests)), digests)
            for entry, value in zip(batch, values, strict=True):
                digest = entry["source_sha256"]
                readings[digest].append(value)
                assessment = {"version": 1, "size": list(entry["size"]), "readings": readings[digest]}
                progress.verify(lock=True)
                record = database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_quality_policy))
                if record is None:
                    record = WebsiteImageQuality(customer_id=customer_id, source_sha256=digest, policy=panorama_quality_policy)
                    database.session.add(record)
                record.assessment, record.sha256 = assessment, inventory_digest(assessment)
                database.session.commit()
            publish(readings)
    return readings
