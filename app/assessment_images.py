from app.assessment_document_bundle import document_json
from app.source_image_data import source_image_entry, source_image_limits
from app.source_image_server import SourceImageReader


class MissingImageInspection(ValueError):
    pass


def assessment_image_entries(root, images, collection=False):
    count, maximum_bytes, _ = source_image_limits(collection)
    if len(images) > count:
        raise ValueError("Originalbildprüfung überschreitet ihre Anzahl eigener Bildreferenzen")
    entries = [source_image_entry(index, path, root) for index, path in enumerate(images)]
    if sum(entry["bytes"] for entry in entries) > maximum_bytes:
        raise ValueError("Originalbildprüfung überschreitet ihre Eingabegrenze")
    return entries


def bind_assessment_images(bundle, entries):
    if not entries:
        return
    bundle.manifest["images"] = entries
    bundle.manifest_path.write_bytes(document_json(bundle.manifest))


def verify_assessment_images(bundle, required):
    try:
        SourceImageReader(bundle.manifest_path).verify_inspections(required)
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise MissingImageInspection("Erforderliche gezielte Originalbildprüfung fehlt oder wurde verändert") from error
