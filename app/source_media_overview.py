import hashlib
from io import BytesIO
from pathlib import PurePosixPath

from PIL import Image, ImageDraw

from app.rebuild_visual_assets import own_visual_asset, visual_asset_fields, visual_asset_metadata
from app.source_media_layout import bitmap_label_height, bitmap_overview_layout

bitmap_qualities = {"KEEP", "NATIVE_SIZE", "ORIGINAL_SIZE", "ORIGINAL"}
bitmap_suffixes = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".avif"}
overview_fields = {"kind", "policy", "page_index", "members", "sha256", "bytes", "width", "height"}


def original_bitmap_media(media):
    return [entry for entry in media if entry.get("quality") in bitmap_qualities and PurePosixPath(entry["path"]).suffix.lower() in bitmap_suffixes]


def bitmap_overview_groups(members):
    groups, group = [], []
    for member in members:
        bitmap_overview_layout([member])
        try:
            bitmap_overview_layout([*group, member])
        except ValueError:
            groups.append(group)
            group = []
        group.append(member)
    return [*groups, *([group] if group else [])]


def bitmap_overview(members, contents):
    if not members or len(members) != len(contents) or bitmap_overview_groups(members) != [members]:
        raise ValueError("Medienübersicht benötigt einen vollständigen begrenzten Bildsatz")
    positions, size = bitmap_overview_layout(members)
    image = Image.new("RGB", size, "white")
    drawing = ImageDraw.Draw(image)
    for index, (member, content, (left, top)) in enumerate(zip(members, contents, positions, strict=True)):
        if len(content) != member["bytes"] or hashlib.sha256(content).hexdigest() != member["sha256"]:
            raise ValueError("Medienübersicht erhielt andere Bilddateien als ihre gebundenen Originale")
        with Image.open(BytesIO(content)) as original:
            if [original.width, original.height] != [member["width"], member["height"]]:
                raise ValueError("Medienübersicht besitzt widersprüchliche unverkleinerte Bildmaße")
            if getattr(original, "n_frames", 1) != 1:
                raise ValueError("Animierte Originalmedien benötigen ihre vollständigen gesonderten Zustandsbelege")
            original.seek(0)
            tile = original.convert("RGBA")
            image.paste(tile, (left, top + bitmap_label_height), tile)
        drawing.text((left, top + 4), f"{index + 1}: {PurePosixPath(member['path']).name[:24]}", fill="black")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), image.size


def original_bitmap_overviews(media, inventory, source_hashes, read, page_index):
    members = [visual_asset_metadata(entry, inventory, source_hashes) for entry in original_bitmap_media(media)]
    result = []
    for group in bitmap_overview_groups(members):
        content, size = bitmap_overview(group, [read(member["path"]) for member in group])
        result.append(
            {
                "kind": "ORIGINAL_BITMAP_OVERVIEW",
                "policy": 1,
                "page_index": page_index,
                "members": group,
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
                "width": size[0],
                "height": size[1],
            }
        )
    return result


def original_bitmap_overview_input(build_id, entry, context):
    if set(entry) != overview_fields or entry["kind"] != "ORIGINAL_BITMAP_OVERVIEW" or type(entry["policy"]) is not int or entry["policy"] != 1:
        raise ValueError("Originalmedienübersicht benötigt ihren vollständigen eigenen Darstellungsvertrag")
    if type(entry["page_index"]) is not int or entry["page_index"] != context["page_index"]:
        raise ValueError("Originalmedienübersicht gehört zu einer anderen Originalseite")
    members = entry["members"]
    if not isinstance(members, list) or not 1 <= len(members) <= 32 or any(not isinstance(member, dict) for member in members):
        raise ValueError("Originalmedienübersicht benötigt eindeutige vollständige Originalzuordnungen")
    if len({member.get("path") for member in members}) != len(members):
        raise ValueError("Originalmedienübersicht benötigt eindeutige vollständige Originalzuordnungen")
    library = {member["path"]: member for member in context.get("prepared_materials", {}).get("media", [])}
    contents = []
    for member in members:
        if not isinstance(member, dict) or set(member) != visual_asset_fields:
            raise ValueError("Originalmedienübersicht besitzt eine unvollständige Bildherkunft")
        actual = library.get(member["path"], {})
        if any(member[key] != actual.get(key) for key in ["path", "url", "quality", "sha256", "width", "height"]):
            raise ValueError("Originalmedienübersicht enthält ein fremdes oder verändertes Bild")
        contents.append(own_visual_asset(build_id, member, bitmap_qualities))
    content, size = bitmap_overview(members, contents)
    if [entry["width"], entry["height"]] != list(size) or len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
        raise ValueError("Originalmedienübersicht wurde seit ihrer Vorbereitung verändert")
    return content
