from app.agent_errors import CodexExecutionError
from app.assessment_document_bundle import document_json
from app.media_formats import verified_image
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


def write_assessment_images(root, images):
    references = []
    for index, content in enumerate(images):
        extension, _, _ = verified_image(content)
        path = root / f"original-{index}{extension}"
        path.write_bytes(content)
        path.chmod(0o600)
        references.append(path)
    return references


def validate_image_attachments(images, documents, collection):
    if not collection and (len(images) > 8 or sum(map(len, images)) > 8 * 1024 * 1024):
        raise CodexExecutionError("Originalfunktionsprüfung überschreitet acht Bildreferenzen oder 8 MiB")
    count, maximum_bytes, _ = source_image_limits(bool(documents) or collection)
    if len(images) + len(documents) > count or sum(map(len, [*images, *documents])) > maximum_bytes:
        raise CodexExecutionError("Originalbildsammlung überschreitet ihren vollständig gebundenen Umfang")
