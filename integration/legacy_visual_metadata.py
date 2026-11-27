import hashlib

from app.rebuild_material_scope import scope_prepared_files
from app.rebuild_panorama_visuals import panorama_overview
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_media_overview import bitmap_overview, bitmap_overview_groups, original_bitmap_media


def visual_asset_metadata(entry, inventory, source_hashes):
    return {
        **{key: entry[key] for key in ["path", "url", "quality", "sha256", "width", "height"]},
        "bytes": inventory[entry["path"]],
        "source_sha256": source_hashes[entry["path"]],
    }


def prepared_visual_metadata(media, inventory, source_hashes):
    return [visual_asset_metadata(entry, inventory, source_hashes) for entry in media if entry.get("quality") in {"RESTORE", "REBUILD"}]


def panorama_visual_metadata(media, source, inventory, source_hashes, read):
    library = {entry["url"]: entry for entry in media}
    result = []
    for page_index, page in enumerate(source["pages"]):
        members = []
        for tour_index, tour in enumerate(page.get("panoramas", [])):
            for scene_index, scene in enumerate(tour["scenes"]):
                if len(scene["faces"]) != 6:
                    raise ValueError("Panorama-Planungsübersicht benötigt alle sechs Richtungen jeder Originalszene")
                for face, url in enumerate(scene["faces"]):
                    entry = library.get(url)
                    if not entry or entry.get("quality") != "ORIGINAL_PROJECTION":
                        raise ValueError("Panorama-Planungsübersicht benötigt jede vorbereitete Originalfläche")
                    members.append({**visual_asset_metadata(entry, inventory, source_hashes), "tour": tour_index, "scene": scene_index, "face": face})
        for offset in range(0, len(members), 18):
            group = members[offset : offset + 18]
            contents = [read(entry["path"]) for entry in group]
            if any(hashlib.sha256(content).hexdigest() != entry["sha256"] for content, entry in zip(contents, group, strict=True)):
                raise ValueError("Panorama-Planungsübersicht erhielt veränderte vorbereitete Bilddateien")
            content, size = panorama_overview(group, contents)
            result.append(
                {
                    "kind": "PANORAMA_OVERVIEW",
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


def original_media_visual_metadata(review, catalogue, media, inventory, source_hashes, read):
    source = apply_original_projection(review["source"], native_original_projection(review["source"], catalogue))
    result = []
    fields = {"panoramas": "panorama_bindings", "catalogs": "catalog_bindings", "location_collections": "map_bindings"}
    for index, original in enumerate(source["pages"]):
        selected = {key: [entry for entry in review.get(field, []) if entry["source_page"] == index] for key, field in fields.items()}
        scope_prepared_files({"media": media}, original, selected)
        result.extend(original_bitmap_overviews(selected["media"], inventory, source_hashes, read, index))
    return result
