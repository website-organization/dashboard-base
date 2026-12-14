import hashlib
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from PIL import Image, ImageDraw

resource_bitmap_kind = "ORIGINAL_RESOURCE_BITMAP_OVERVIEW"
resource_bitmap_suffixes = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".avif"}


def resource_bitmap_frames(content, identity):
    if len(content) != identity["resource_bytes"] or hashlib.sha256(content).hexdigest() != identity["resource_sha256"]:
        raise ValueError("Originalressourcen-Bild stimmt nicht mit seinen gesicherten Antwortbytes überein")
    frames = []
    with Image.open(BytesIO(content)) as image:
        if image.format == "ICO" and len(image.ico.sizes()) > 1:
            raise ValueError("Mehrere Original-Iconvarianten benötigen ihre vollständigen eigenen Zustandsbelege")
        count = getattr(image, "n_frames", 1)
        if not 1 <= count <= 256 or min(image.size) < 1:
            raise ValueError("Originalressourcen-Bild benötigt getrennte vollständige Zustands- oder Größenbelege")
        if image.width * image.height * count > 64 * 1024 * 1024:
            raise ValueError("Originalressourcen-Bild überschreitet seinen vollständig decodierbaren Bildumfang")
        for index in range(count):
            image.seek(index)
            pixels = image.convert("RGBA").tobytes()
            duration = image.info.get("duration", 0)
            if type(duration) is not int or not 0 <= duration <= 3600000:
                raise ValueError("Originalanimation besitzt keine begrenzte tatsächliche Bilddauer")
            metadata = {
                **identity,
                "frame": index,
                "frame_count": count,
                "duration_ms": duration,
                "width": image.width,
                "height": image.height,
                "rgba_sha256": hashlib.sha256(pixels).hexdigest(),
            }
            scale = min(1, 4064 / image.width, 4052 / image.height)
            if scale < 1:
                metadata.update(preview_width=max(1, int(image.width * scale)), preview_height=max(1, int(image.height * scale)))
            frames.append((metadata, pixels))
    return frames


def resource_bitmap_layout(members):
    if not members or len(members) > 256:
        raise ValueError("Originalressourcen-Übersicht benötigt einen begrenzten vollständigen Bildsatz")
    left, top, row_height, width = 8, 8, 0, 64
    positions = []
    for member in members:
        tile_width = max(200, member.get("preview_width", member["width"]))
        tile_height = member.get("preview_height", member["height"]) + 28
        if tile_width > 4080 or tile_height > 4080:
            raise ValueError("Unverkleinerte Originalressource passt nicht in ihren vollständigen Bildnachweis")
        if left + tile_width > 4088:
            left, top, row_height = 8, top + row_height + 8, 0
        if top + tile_height + 8 > 4096:
            raise ValueError("Originalressourcen benötigen getrennte vollständige Bildgruppen")
        positions.append((left, top))
        width = max(width, left + tile_width + 8)
        left += tile_width + 8
        row_height = max(row_height, tile_height)
    return positions, (width, max(64, top + row_height + 8))


def resource_bitmap_groups(frames):
    groups, group = [], []
    for frame in frames:
        resource_bitmap_layout([frame[0]])
        try:
            resource_bitmap_layout([entry[0] for entry in [*group, frame]])
        except ValueError:
            groups.append(group)
            group = []
        group.append(frame)
    return [*groups, *([group] if group else [])]


def resource_bitmap_sheet(frames, page_index):
    members = [entry[0] for entry in frames]
    positions, size = resource_bitmap_layout(members)
    image = Image.new("RGB", size, "#d8dee9")
    drawing = ImageDraw.Draw(image)
    for index, ((member, pixels), (left, top)) in enumerate(zip(frames, positions, strict=True)):
        if hashlib.sha256(pixels).hexdigest() != member["rgba_sha256"]:
            raise ValueError("Originalressourcen-Übersicht besitzt veränderte tatsächliche Bildpixel")
        original = Image.frombytes("RGBA", (member["width"], member["height"]), pixels)
        if "preview_width" in member:
            original = original.resize((member["preview_width"], member["preview_height"]), Image.Resampling.LANCZOS)
        image.paste(original, (left, top + 24), original)
        name = PurePosixPath(urlsplit(member["url"]).path).name[:22]
        label = f"{index + 1}: {name} {member['frame'] + 1}/{member['frame_count']}"
        if "preview_width" in member:
            label += " Vorschau"
        drawing.text((left, top + 4), label, fill="black")
    output = BytesIO()
    image.save(output, format="PNG")
    content = output.getvalue()
    return {
        "kind": resource_bitmap_kind,
        "policy": 1,
        "page_index": page_index,
        "members": members,
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "width": size[0],
        "height": size[1],
    }, content
