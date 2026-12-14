import hashlib

from app.assessment_document_bundle import document_json
from app.media_formats import verified_image
from app.source_image_data import source_image_entry


def bind_image_catalogue(bundle, sources):
    root = bundle.root
    directory = root / "source-images"
    directory.mkdir(mode=0o700)
    entries, known = [], {}
    for content, origin in sources():
        digest = hashlib.sha256(content).hexdigest()
        if digest in known:
            entries[known[digest]]["origins"].append(origin)
            continue
        index = len(entries)
        extension, _, _ = verified_image(content)
        path = root / f"original-{index}{extension}"
        path.write_bytes(content)
        path.chmod(0o600)
        entry = source_image_entry(index, path, root, len(content))
        entries.append({**entry, "image": index, "origins": [origin]})
        known[digest] = index
    if not entries:
        raise ValueError("Design benötigt betrachtbare Bilder der aktuellen Erfassung")
    for entry in entries:
        path = directory / f"{entry['index']}.json"
        path.write_bytes(document_json(entry))
        path.chmod(0o600)
    bundle.manifest["image_catalogue"] = {"count": len(entries), "directory": directory.name}
    bundle.manifest_path.write_bytes(document_json(bundle.manifest))
