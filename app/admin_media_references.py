import hashlib
import json
from pathlib import Path

from PIL import Image

from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.website_media_access import MediaGoalAccess


def prepare_media_references(task, site, directory):
    references = []
    for index, name in enumerate(task.get("references", []), 1):
        source = site / name
        if source.resolve() != source or not source.is_relative_to(site):
            raise ValueError("Medienreferenz muss eine unverknüpfte lokale Bilddatei sein")
        if source.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("Medienreferenz überschreitet 20 MiB")
        content = source.read_bytes()
        folder = directory / "referenzen" / str(index)
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        target = folder / ("original" + source.suffix)
        write_artifact_file(target, content)
        references.append({"id": f"reference-{index}", "source": name, "path": str(target), "sha256": hashlib.sha256(content).hexdigest()})
    return references


def inspect_media_reference(reference):
    path = Path(reference["path"])
    content = read_artifact_file(path, maximum=20 * 1024 * 1024)
    if hashlib.sha256(content).hexdigest() != reference["sha256"]:
        raise ValueError("Gesicherte Medienreferenz wurde verändert")
    access = MediaGoalAccess(path.parent, path, lambda **values: None)
    result = access.call("inspect_medium", {"variant": "original"})
    with Image.open(access.original_view()) as image:
        metadata = {"variant": reference["id"], "source": reference["source"], "width": image.width, "height": image.height, "format": image.format}
    return result + [{"type": "inputText", "text": json.dumps(metadata)}]
