import base64
import hashlib
from io import BytesIO
from pathlib import PurePosixPath

from PIL import Image

from app.agent_files import website_path
from app.build_artifact_files import read_artifact_file
from app.media_formats import verified_image
from app.source_image_data import source_image_crop
from app.website_limits import maximum_website_file_bytes


def inspect_website_image(access, arguments):
    if not isinstance(arguments, dict) or set(arguments) - {"path", "box", "frame"}:
        raise ValueError("Bildzugriff benötigt einen eigenen Bildpfad und gültige Ausschnittparameter")
    name = website_path(arguments["path"], media=True)
    root, relative = access.workspace.site, PurePosixPath(name)
    if any((root / parent).is_symlink() for parent in [relative, *relative.parents]):
        raise ValueError("Bildzugriff erlaubt keine Verknüpfungen")
    if name not in access.workspace.inventory():
        raise ValueError("Bild gehört nicht zum eigenen Website-Projekt")
    content = read_artifact_file(root / name, maximum_website_file_bytes)
    verified_image(content)
    digest = hashlib.sha256(content).hexdigest()
    expected = next((entry.get("sha256") for entry in access.inputs.get("media_library", []) if entry.get("path") == name), None)
    if expected and expected != digest:
        raise ValueError("Website-Bild stimmt nicht mit seinem bereitgestellten Mediennachweis überein")
    frame, box = arguments.get("frame", 0), arguments.get("box")
    with Image.open(BytesIO(content)) as image:
        frames = getattr(image, "n_frames", 1)
        if type(frame) is not int or not 0 <= frame < frames or frames > 256 or image.width * image.height * frames > 64000000:
            raise ValueError("Bildzustand liegt außerhalb des eigenen sicher lesbaren Originals")
        metadata = {"path": name, "sha256": digest, "width": image.width, "height": image.height, "frames": frames, "frame": frame}
        if box is None:
            image.seek(frame)
            transparent = "A" in image.getbands() or "transparency" in image.info
            preview = image.convert("RGBA" if transparent else "RGB")
            maximum = 1000 if transparent else 1600
            preview.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
            output = BytesIO()
            preview.save(output, format="PNG" if transparent else "JPEG", quality=95)
            encoded = output.getvalue()
            metadata.update(preview_width=preview.width, preview_height=preview.height)
            mime = "image/png" if transparent else "image/jpeg"
        else:
            encoded, proof = source_image_crop({"index": 0, "bytes": len(content), **metadata}, content, {"image": 0, "box": box, "frame": frame})
            metadata["crop"] = proof
            mime = "image/png"
    if len(encoded) > 4 * 1024 * 1024:
        raise ValueError("Bildansicht überschreitet ihre Ausgabegrenze; verwende einen kleineren Originalausschnitt")
    return {"metadata": metadata, "image_url": "data:" + mime + ";base64," + base64.b64encode(encoded).decode()}
