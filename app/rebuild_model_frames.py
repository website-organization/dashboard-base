import hashlib
from io import BytesIO

from PIL import Image

from app.build_artifact_records import artifact_records
from app.source_function_inventory import inventory_digest

model_frame_kind = "ARCHIVED_LINKED_MODEL_FRAME"


def model_frame_rows(build_id, archive, digest):
    return next(
        iter(
            [
                row
                for row in artifact_records("resources", build_id)
                if (row.build_id == build_id) and (row.source_sha256 == archive) and (row.resource_key == digest)
            ]
        ),
        None,
    )


def model_frame_metadata(row):
    if row.content_type != "image/jpeg" or row.sha256 != hashlib.sha256(row.content).hexdigest() or row.size != len(row.content):
        raise ValueError("Gespeicherte 3D-Modellansicht stimmt nicht mit ihren archivierten Bildbytes überein")
    with Image.open(BytesIO(row.content)) as image:
        width, height = image.size
        if image.format != "JPEG":
            raise ValueError("Archivierte 3D-Modellansicht besitzt ein ungültiges Bildformat")
        image.verify()
    return {"kind": model_frame_kind, "sha256": row.sha256, "bytes": row.size, "width": width, "height": height}


def stored_model_frame_visuals(build_id, review):
    browser = review.get("linked_model_browser", {})
    documents = review.get("linked_model_documents", {})
    result = {}
    if browser.get("documents") != documents.get("archive_identity"):
        return {}
    for address, receipt in browser.get("pages", {}).items():
        reading = receipt.get("visible_labels", {}).get("initial", {})
        digest = receipt.get("visible_frames", {}).get("initial")
        if not digest or reading.get("frame_sha256") != digest or not reading.get("reading_complete") or not reading.get("labels_read_twice"):
            continue
        if address not in documents.get("documents", {}):
            continue
        archive = inventory_digest({"rendered_model": receipt["binding"]})
        document = documents["documents"][address]
        row = model_frame_rows(build_id, archive, digest)
        if row is None:
            continue
        if row.url != document["final_url"] or row.sha256 != digest:
            raise ValueError("3D-Modellbild besitzt eine abweichende Herkunft")
        result[address] = {
            **model_frame_metadata(row),
            "archive": archive,
            "viewer_url": document["final_url"],
            "document_sha256": document["document_sha256"],
        }
    return {"model_frame_visuals": result} if result else {}


def include_model_frame_visuals(context, materials):
    available = materials.get("model_frame_visuals", {})
    if not available or not context.get("linked_model_viewers"):
        return
    prepared = list(context["prepared_visual_evidence"])
    original = context["visual_evidence"]
    remaining = 8 * 1024 * 1024 - sum(entry["bytes"] for entry in [*original, *prepared])
    attached = []
    for viewer in context["linked_model_viewers"]:
        evidence = available.get(viewer["url"])
        marking = viewer.get("visible_model_markings", {}).get("initial", {})
        if not evidence or evidence["sha256"] != marking.get("frame_sha256") or evidence["document_sha256"] != viewer["document_sha256"]:
            continue
        if len(prepared) >= 6 or evidence["bytes"] > remaining:
            break
        attached.append({"image": len(original) + len(prepared), "viewer_url": viewer["url"], "sha256": evidence["sha256"]})
        prepared.append(evidence)
        remaining -= evidence["bytes"]
    if attached:
        context["prepared_visual_evidence"] = context["prepared_materials"]["prepared_visuals"] = prepared
        context["linked_model_frame_images"] = attached
        context["linked_model_acceptance"] += " linked_model_frame_images nennt die Bildnummer des gebundenen Modellaufdrucks zur Sichtprüfung."


def original_model_frame_input(build_id, entry):
    row = model_frame_rows(build_id, entry["archive"], entry["sha256"])
    if row is None or row.url != entry["viewer_url"] or any(entry[key] != value for key, value in model_frame_metadata(row).items()):
        raise ValueError("Nachbauplanung benötigt das unveränderte verlinkte Original-Modellbild")
    return row.content
