import hashlib
import re
from io import BytesIO
from pathlib import Path
from runpy import run_path

from PIL import Image, ImageStat

private_image_bytes = run_path(str(Path(__file__).with_name("assessment_document_files.py")))["private_document_bytes"]


def source_image_limits(collection=False):
    return (1024, 128 * 1024 * 1024, 4096) if collection else (8, 8 * 1024 * 1024, 64)


def source_image_entry(index, path, root, maximum_bytes=8 * 1024 * 1024):
    if path.parent != root or not re.fullmatch(r"original-" + str(index) + r"\.(png|jpg|webp|gif|ico|avif)", path.name):
        raise ValueError("Bildreferenz gehört nicht zum eigenen manifestierten Auftrag")
    content = private_image_bytes(path, maximum_bytes)
    with Image.open(BytesIO(content)) as image:
        width, height, frames = image.width, image.height, getattr(image, "n_frames", 1)
        if width * height > 40000000 or frames > 256 or width * height * frames > 64000000:
            raise ValueError("Bildreferenz überschreitet ihre Pixel- oder Zustandsgrenze")
        image.verify()
    return {
        "index": index,
        "path": path.name,
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "width": width,
        "height": height,
        "frames": frames,
    }


def source_image_crop(entry, content, arguments):
    if not isinstance(arguments, dict) or not {"image", "box"} <= set(arguments) <= {"image", "box", "rotation", "scale", "frame", "faint_text"}:
        raise ValueError("Bildausschnitt benötigt eindeutige begrenzte Parameter")
    faint = arguments.get("faint_text", False)
    if type(faint) is not bool:
        raise ValueError("Die Kontrastansicht benötigt einen booleschen Wert")
    box = arguments["box"]
    rotation, scale, frame = arguments.get("rotation", 0), arguments.get("scale", 1), arguments.get("frame", 0)
    numbers = [arguments["image"], rotation, scale, frame]
    if not isinstance(box, list) or len(box) != 4 or any(type(value) is not int for value in [*box, *numbers]):
        raise ValueError("Bildausschnitt benötigt ganzzahlige eigene Koordinaten")
    left, top, width, height = box
    if arguments["image"] != entry["index"] or rotation not in {0, 90, 180, 270} or not 1 <= scale <= 4 or not 0 <= frame < entry["frames"]:
        raise ValueError("Bildausschnitt enthält eine fremde Referenz oder ungültige Transformation")
    if min(left, top) < 0 or min(width, height) < 1 or left + width > entry["width"] or top + height > entry["height"]:
        raise ValueError("Bildausschnitt liegt außerhalb seiner eigenen Originalpixel")
    if max(width, height) * scale > 4096 or width * height * scale * scale > 4194304:
        raise ValueError("Bildausschnitt überschreitet seine Ausgabegrenze")
    if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
        raise ValueError("Originalbild wurde nach seiner Manifestierung verändert")
    with Image.open(BytesIO(content)) as image:
        image.seek(frame)
        crop = image.convert("RGBA").crop((left, top, left + width, top + height))
    if faint:
        backdrop = Image.new("RGBA", crop.size, "white")
        backdrop.alpha_composite(crop)
        gray = backdrop.convert("L")
        median = ImageStat.Stat(gray).median[0]
        crop = gray.point([min(255, max(0, 128 + 12 * (level - median))) for level in range(256)])
    if rotation:
        crop = crop.transpose({90: Image.Transpose.ROTATE_90, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_270}[rotation])
    crop = crop.resize((crop.width * scale, crop.height * scale), Image.Resampling.NEAREST)
    output = BytesIO()
    crop.save(output, format="PNG")
    encoded = output.getvalue()
    if len(encoded) > 4 * 1024 * 1024:
        raise ValueError("Bildausschnitt überschreitet seine begrenzte PNG-Ausgabe")
    proof = {
        "image": entry["index"],
        "source_sha256": entry["sha256"],
        "box": box,
        "frame": frame,
        "rotation": rotation,
        "scale": scale,
        **({"faint_text": True} if faint else {}),
        "width": crop.width,
        "height": crop.height,
        "png_sha256": hashlib.sha256(encoded).hexdigest(),
    }
    return encoded, proof
