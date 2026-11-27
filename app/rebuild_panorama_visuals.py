import hashlib
from io import BytesIO

from PIL import Image, ImageDraw, ImageOps

from app.rebuild_visual_assets import own_visual_asset, visual_asset_fields

overview_fields = {"kind", "policy", "page_index", "members", "sha256", "bytes", "width", "height"}


def panorama_overview(members, contents):
    if not 6 <= len(members) <= 18 or len(members) % 6 or len(members) != len(contents):
        raise ValueError("Panorama-Planungsübersicht benötigt ihre vollständigen gebundenen Flächen")
    image = Image.new("RGB", (6 * 384, ((len(members) + 5) // 6) * 408), "white")
    drawing = ImageDraw.Draw(image)
    for index, (member, content) in enumerate(zip(members, contents, strict=True)):
        with Image.open(BytesIO(content)) as original:
            if original.width != original.height:
                raise ValueError("Panorama-Planungsübersicht benötigt vollständige quadratische Originalflächen")
            tile = ImageOps.contain(original.convert("RGB"), (384, 384), Image.Resampling.LANCZOS)
            left, top = (index % 6) * 384, (index // 6) * 408
            image.paste(tile, (left + (384 - tile.width) // 2, top + 24 + (384 - tile.height) // 2))
            label = f"{index + 1}: tour {member['tour']}, scene {member['scene']}, face {member['face']}"
            drawing.text((left + 8, top + 4), label, fill="black")
    output = BytesIO()
    image.save(output, format="JPEG", quality=90, subsampling=0)
    return output.getvalue(), image.size


def panorama_visual_input(build_id, entry, context):
    if set(entry) != overview_fields or entry["kind"] != "PANORAMA_OVERVIEW" or type(entry["policy"]) is not int or entry["policy"] != 1:
        raise ValueError("Panorama-Planungsübersicht besitzt keinen vollständigen gültigen Darstellungsvertrag")
    if type(entry["page_index"]) is not int or entry["page_index"] != context["page_index"]:
        raise ValueError("Panorama-Planungsübersicht gehört zu einer anderen Originalseite")
    members = entry["members"]
    if not isinstance(members, list) or not 6 <= len(members) <= 18 or len(members) % 6:
        raise ValueError("Panorama-Planungsübersicht besitzt keine vollständige Flächenzuordnung")
    contents = []
    library = {value["path"]: value for value in context.get("prepared_materials", {}).get("media", [])}
    for member in members:
        if not isinstance(member, dict) or set(member) != visual_asset_fields | {"tour", "scene", "face"}:
            raise ValueError("Panorama-Planungsübersicht besitzt eine unvollständige Originalzuordnung")
        if any(type(member[key]) is not int or member[key] < 0 for key in ["tour", "scene", "face"]) or member["face"] > 5:
            raise ValueError("Panorama-Planungsübersicht besitzt eine ungültige Originalrichtung")
        media = library.get(member["path"], {})
        if any(member[key] != media.get(key) for key in ["path", "url", "quality", "sha256", "width", "height"]):
            raise ValueError("Panorama-Planungsübersicht enthält keine eigene aktuelle vorbereitete Fläche")
        contents.append(own_visual_asset(build_id, {key: member[key] for key in visual_asset_fields}, {"ORIGINAL_PROJECTION"}))
    for offset in range(0, len(members), 6):
        cube = members[offset : offset + 6]
        if [value["face"] for value in cube] != list(range(6)) or len({(value["tour"], value["scene"]) for value in cube}) != 1:
            raise ValueError("Panorama-Planungsübersicht verändert die ursprüngliche Szenen- und Flächenreihenfolge")
    content, size = panorama_overview(members, contents)
    if [entry["width"], entry["height"]] != list(size) or entry["bytes"] != len(content) or entry["sha256"] != hashlib.sha256(content).hexdigest():
        raise ValueError("Panorama-Planungsübersicht wurde seit ihrer Erstellung verändert")
    return content
