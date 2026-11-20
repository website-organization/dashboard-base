import math
from io import BytesIO

from PIL import Image


def panorama_scene_groups(source):
    groups = {}
    for page in source["pages"]:
        for tour in page.get("panoramas", []):
            for scene in tour["scenes"]:
                key = tuple(scene["faces"])
                if len(key) == len(set(key)) == 6 and isinstance(scene.get("url"), str) and scene["url"]:
                    groups.setdefault(key, {"url": scene["url"], "faces": list(key), "size": scene["face_size"], "scale": scene["tile_scale"]})
    return list(groups.values())


def panorama_signature(content, scale):
    with Image.open(BytesIO(content)) as image:
        extent = image.width / scale
        offset = (image.width - extent) / 2
        pixels = list(image.convert("L").resize((24, 24), Image.Resampling.LANCZOS, box=(offset, offset, offset + extent, offset + extent)).getdata())
    mean = sum(pixels) / len(pixels)
    deviation = math.sqrt(sum((value - mean) ** 2 for value in pixels) / len(pixels))
    return [(value - mean) / deviation for value in pixels] if deviation >= 2 else None


def panorama_variant_candidates(source, entries, library, assessments):
    groups = panorama_scene_groups(source)
    signatures = {}
    for group in groups:
        signatures[tuple(group["faces"])] = [
            panorama_signature(entries[library[url]["source_sha256"]]["content"], group["scale"]) for url in group["faces"]
        ]
    result = []
    for original in groups:
        qualities = [assessments.get(library[url]["source_sha256"]) for url in original["faces"]]
        if not all(item and item["kind"] in {"PHOTO", "PORTRAIT", "BANNER", "OTHER"} for item in qualities):
            continue
        if not any(item["decision"] == "RESTORE" for item in qualities):
            continue
        ranked = []
        for candidate in groups:
            if candidate["size"] < original["size"] * 1.25:
                continue
            if not all(assessments.get(library[url]["source_sha256"], {}).get("decision") == "KEEP" for url in candidate["faces"]):
                continue
            distances = []
            for first, second in zip(signatures[tuple(original["faces"])], signatures[tuple(candidate["faces"])], strict=True):
                if first is not None and second is not None:
                    distances.append(sum(abs(a - b) for a, b in zip(first, second, strict=True)) / len(first))
            if len(distances) >= 3:
                ranked.append((sum(distances) / len(distances), candidate))
        ranked.sort(key=lambda item: item[0])
        if not ranked or ranked[0][0] > 0.45 or len(ranked) > 1 and ranked[1][0] - ranked[0][0] < 0.15:
            continue
        result.append({"source": original, "candidate": ranked[0][1], "distance": round(ranked[0][0], 6), "status": "PROPOSED"})
    return result
