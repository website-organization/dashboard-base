import re

from app.source_missing_images import missing_image_urls
from app.source_original_display import original_display_bounds


def visible_source_media(original):
    return {
        item["url"]
        for item in original.get("media", [])
        if item.get("initially_hidden") is not True and item.get("kind") not in {"panorama-content", "panorama-face"}
    }


def source_media_scope(review, original):
    visible = visible_source_media(original)
    required = {item["url"] for item in original.get("media", []) if item.get("kind") in {"img", "source", "image", "poster", "background"}} & visible
    result, covered = {}, missing_image_urls(review) & visible
    for entry in review.get("media_library", []):
        if not visible & {entry["url"], *entry.get("source_urls", [])}:
            continue
        covered.update({entry["url"], *entry.get("source_urls", [])})
        facts = entry.get("source_information")
        if facts and facts["kind"] in {"TEXT_GRAPHIC", "DECORATIVE"}:
            continue
        digest = entry.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Sichtbares Originalbild besitzt keinen gebundenen vorbereiteten Bildinhalt")
        native = entry.get("quality") == "NATIVE_SIZE"
        width, height = entry.get("width"), entry.get("height")
        if entry.get("quality") == "ORIGINAL_SIZE":
            native = True
            width, height = original_display_bounds(review, original, entry)
        if native and (type(width) is not int or width < 1 or type(height) is not int or height < 1):
            raise ValueError("Originalbild benötigt gültige natürliche Pixelgrenzen")
        result[digest] = {"sha256": digest, "native_width": width if native else None, "native_height": height if native else None}
    if required - covered:
        raise ValueError("Sichtbare Originalbilder sind nicht vollständig unabhängig vorbereitet")
    return list(result.values())
