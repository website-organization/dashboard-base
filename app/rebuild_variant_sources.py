from urllib.parse import urldefrag

from app.resource_bitmap_frames import resource_bitmap_layout
from app.source_media_layout import bitmap_label_height, bitmap_overview_layout


def missing_variant_originals(media):
    result = {}
    for asset in media:
        confirmed = {
            (proof["identity"]["original_url"], proof["identity"]["original_sha256"])
            for proof in asset.get("original_variant_assessments", [])
            if proof["identity"]["candidate_sha256"] == asset["sha256"]
        }
        for address in asset.get("source_urls", []):
            url = urldefrag(address)[0]
            if url == urldefrag(asset["url"])[0]:
                continue
            binding = {"path": asset["path"], "sha256": asset["sha256"], "confirmed": {digest for source, digest in confirmed if source == address}}
            if url in result and result[url] != binding:
                raise ValueError("Eine ursprüngliche Bildvariante besitzt widersprüchliche vorbereitete Zuordnungen")
            result[url] = binding
    return result


def unverified_variant_response(response, binding):
    if not binding or not isinstance(response, dict) or response.get("status") != "CAPTURED":
        return False
    mime = response.get("content_type", "").partition(";")[0].strip().lower()
    return mime in {"image/jpeg", "image/png", "image/webp", "image/gif", "image/avif"} and response["sha256"] not in {
        binding["sha256"],
        *binding["confirmed"],
    }


def variant_planning_instructions(context):
    if any(entry.get("compare_prepared_variants") for entry in context.get("prepared_visual_evidence", [])):
        return (
            " compare_prepared_variants ordnet gesicherte Originalpixel ihren vorbereiteten Ersatzbildern über Pfad und Prüfsumme zu. "
            "Vergleiche dieselben Motive, Beschriftungen und Ausschnitte in den beiden Bildübersichten. "
            "variant_pixel_comparisons enthält dazu die zugehörigen Ausschnitte für inspect_source_image. Prüfe beide Originaldateien getrennt. "
            "Eine URL-Zuordnung allein belegt keine inhaltliche Übereinstimmung."
        )
    return ""


def variant_comparison_regions(context):
    evidence = context.get("prepared_visual_evidence", [])
    if not any(sheet.get("compare_prepared_variants") for sheet in evidence):
        return {}
    originals, prepared = [], {}
    for index, sheet in enumerate(evidence, len(context.get("visual_evidence", []))):
        source = sheet.get("compare_prepared_variants")
        if not source and sheet.get("kind") != "ORIGINAL_BITMAP_OVERVIEW":
            continue
        members = sheet["members"]
        positions, size = (resource_bitmap_layout if source else bitmap_overview_layout)(members)
        if size != (sheet["width"], sheet["height"]):
            raise ValueError("Planungsvergleich benötigt unveränderte Bildkoordinaten")
        for member, (left, top) in zip(members, positions, strict=True):
            crop = {"image": index, "box": [left, top + bitmap_label_height, member["width"], member["height"]]}
            if source and member["url"] in source:
                archived = {"url": member["url"], "sha256": member["resource_sha256"], "frame": member["frame"], **crop}
                originals.append((source[member["url"]], archived))
            elif not source:
                prepared[member["path"], member["sha256"]] = crop
    return {
        "variant_pixel_comparisons": [
            {"archived": original, "prepared": {**target, **prepared.get((target["path"], target["sha256"]), {})}} for target, original in originals
        ]
    }
