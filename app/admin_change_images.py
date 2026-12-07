import hashlib
from io import BytesIO
from pathlib import PurePosixPath

from PIL import Image, ImageChops, ImageFilter

from app.agent_files import website_path
from app.media_formats import verified_image

image_suffixes = {".png", ".jpg", ".jpeg", ".webp"}


def image_tool():
    properties = {
        "source": {"type": "string"},
        "target": {"type": "string"},
        "radius": {"type": "number", "minimum": 0.1, "maximum": 2},
        "percent": {"type": "integer", "minimum": 1, "maximum": 150},
        "threshold": {"type": "integer", "minimum": 0, "maximum": 10},
    }
    return {
        "type": "function",
        "name": "sharpen_website_image",
        "description": "Schärft ein lokales Bild maßvoll nach; Motiv, Abmessungen und Original bleiben erhalten. Ziel zuerst reservieren.",
        "inputSchema": {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False},
    }


def image_metadata(path):
    content = path.read_bytes()
    extension, mime, _ = verified_image(content)
    if path.suffix.lower() not in image_suffixes or extension != (".jpg" if path.suffix.lower() == ".jpeg" else path.suffix.lower()):
        raise ValueError("Bildformat und Dateiendung stimmen nicht überein")
    with Image.open(BytesIO(content)) as image:
        return {"width": image.width, "height": image.height, "mime": mime, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def sharpen_image(access, arguments):
    source, target = (website_path(arguments[key], media=True) for key in ("source", "target"))
    if source == target or any(PurePosixPath(name).suffix.lower() not in image_suffixes for name in (source, target)):
        raise ValueError("Bildschärfung benötigt getrennte Original- und Zielpfade für PNG, JPEG oder WebP")
    if source not in access.workspace.inventory() or not access.writable(target):
        raise ValueError("Quelle muss zur aktuellen Website und Ziel zum eigenen Änderungs-Goal gehören")
    radius, percent, threshold = (arguments[key] for key in ("radius", "percent", "threshold"))
    if type(radius) not in {int, float} or not 0.1 <= radius <= 2:
        raise ValueError("Schärfungsradius muss zwischen 0,1 und 2 liegen")
    if type(percent) is not int or not 1 <= percent <= 150 or type(threshold) is not int or not 0 <= threshold <= 10:
        raise ValueError("Schärfung benötigt 1–150 Prozent und einen Schwellenwert von 0–10")
    access.claims.require(access.owner, [target])
    if access.digest(target) != access.revisions.get(target):
        raise ValueError("Zieldatei wurde verändert. Erneut reservieren und lesen.")
    original = access.workspace.site / source
    metadata = image_metadata(original)
    with Image.open(original) as image:
        if getattr(image, "is_animated", False):
            raise ValueError("Animierte Bilder dürfen nicht durch ein Einzelbild ersetzt werden")
        alpha = image.convert("RGBA").getchannel("A") if "A" in image.getbands() or "transparency" in image.info else None
        before = image.convert("RGB")
        after = before.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=threshold))
        if ImageChops.difference(before, after).getbbox() is None:
            raise ValueError("Diese Einstellung erzeugt keine sichtbare Pixelschärfung; keine Verbesserung behaupten")
        suffix = PurePosixPath(target).suffix.lower()
        if alpha is not None:
            if suffix in {".jpg", ".jpeg"}:
                raise ValueError("Transparente Bilder müssen PNG oder WebP bleiben")
            after.putalpha(alpha)
        output = BytesIO()
        formats = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
        options = {"lossless": True} if suffix == ".webp" else {"quality": 95, "subsampling": 0} if suffix in {".jpg", ".jpeg"} else {}
        after.save(output, format=formats[suffix], **options, **({"icc_profile": image.info["icc_profile"]} if image.info.get("icc_profile") else {}))
    access.workspace.receive_media({target: output.getvalue()})
    access.validation = None
    access.written.add(target)
    access.revisions[target] = access.digest(target)
    return {
        "source": source,
        "target": target,
        "original": metadata,
        "result": image_metadata(access.workspace.site / target),
        "operation": {"radius": radius, "percent": percent, "threshold": threshold},
    }
