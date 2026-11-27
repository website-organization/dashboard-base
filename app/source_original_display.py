import hashlib
from io import BytesIO

from PIL import Image

from app.media_process import MediaUnavailable
from app.original_catalogue_storage import load_original_catalogue
from app.source_function_inventory import inventory_digest

original_display_policy = 1


def source_display_receipts(review, catalogue, assets):
    source = review["source"]
    identity = inventory_digest(source)
    catalogue_identity = inventory_digest(catalogue)
    if catalogue["source_sha256"] != identity or review["original_catalogue"]["sha256"] != catalogue_identity:
        raise ValueError("Original-Bildgrößen benötigen den unveränderten eigenen Positionsbestand")
    excluded = {
        item["url"] for page in source["pages"] for item in page.get("media", []) if item.get("kind") in {"panorama-face", "panorama-content"}
    }
    archived = {(item["source"]["url"], item["source"]["sha256"]) for item in catalogue["items"] if item["kind"] == "ARCHIVED_RESPONSE"}
    observations = {}
    for item in catalogue["items"]:
        if item["kind"] != "RENDERED_MEDIA":
            continue
        media = item["source"]
        if any(type(media.get(key)) is not int or not 0 < media[key] <= 100000 for key in ["width", "height"]):
            continue
        for origin in item["origins"]:
            page, viewport = origin.get("page"), origin.get("width")
            if origin.get("collection") != "rendered" or origin.get("field") != "media":
                continue
            if type(page) is not int or not 0 <= page < len(source["pages"]) or viewport not in {390, 1440}:
                raise ValueError("Original-Bildgröße besitzt keine eigene gesicherte Seitenansicht")
            observations.setdefault(media["url"], []).append(
                {
                    "page": page,
                    "viewport": viewport,
                    "width": media["width"],
                    "height": media["height"],
                    "position": item["id"],
                    **({"state": origin["state"]} if "state" in origin else {}),
                }
            )
    result = {}
    for asset in assets:
        if (
            asset.source_url not in observations
            or asset.source_url in excluded
            or asset.content_type == "image/svg+xml"
            or asset.source_url in review.get("source_image_recoveries", {})
        ):
            continue
        if "-sharp." in asset.path or not asset.path.startswith("assets/original-"):
            continue
        if (asset.source_url, asset.source_sha256) not in archived:
            raise MediaUnavailable("Original-Bildgrößen benötigen exakt die ursprünglich archivierten Antwortbytes")
        if not asset.content or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise MediaUnavailable("Original-Bildgrößen gehören nicht zu den tatsächlichen eigenen Bildbytes")
        with Image.open(BytesIO(asset.content)) as image:
            if getattr(image, "n_frames", 1) != 1:
                continue
            size = list(image.size)
        placements = sorted(observations[asset.source_url], key=lambda value: (value["page"], value["viewport"], value["position"]))
        result[asset.source_url] = {
            "policy": original_display_policy,
            "source_sha256": identity,
            "catalogue_sha256": catalogue_identity,
            "source_content_sha256": asset.source_sha256,
            "content_sha256": asset.sha256,
            "pixels": size,
            "placements": placements,
        }
    return result


def original_display_receipts(progress, assets):
    if not progress.state.get("original_catalogue"):
        return {}
    return source_display_receipts(progress.state, load_original_catalogue(progress.state, progress.build_id), assets)


def bounded_original_digests(images, receipts):
    eligible, rejected = set(), set()
    for entry in images:
        digest = entry["source_sha256"]
        receipt = receipts.get(entry["source_url"])
        if receipt and receipt["source_content_sha256"] == digest and entry.get("mandatory_quality") is not True:
            eligible.add(digest)
        else:
            rejected.add(digest)
    return eligible - rejected


def page_display_placements(receipt, page):
    if not isinstance(receipt, dict) or receipt.get("policy") != original_display_policy:
        raise ValueError("Unvergrößertes Originalbild benötigt seine gesicherten Darstellungsgrenzen")
    placements = [value for value in receipt.get("placements", []) if value.get("page") == page]
    if not placements or any(type(value.get(key)) is not int or value[key] <= 0 for value in placements for key in ["width", "height"]):
        raise ValueError("Originalbild besitzt keine gemessene sichtbare Größe auf seiner Quellseite")
    return [value for value in placements if "state" not in value] or placements


def placement_bounds(placements):
    return max(value["width"] for value in placements), max(value["height"] for value in placements)


def original_placement_bounds(receipt, page):
    return placement_bounds(page_display_placements(receipt, page))


def original_display_page(review, original):
    pages = [index for index, page in enumerate(review["source"]["pages"]) if page.get("url") == original.get("url")]
    if len(pages) != 1:
        raise ValueError("Original-Bildgröße besitzt keine eindeutige eigene Quellseite")
    return pages[0], inventory_digest(review["source"]), review.get("original_catalogue", {}).get("sha256")


def original_display_limits(page_identity, entry):
    page, source_sha256, catalogue_sha256 = page_identity
    receipt = entry.get("original_display")
    if not isinstance(receipt, dict):
        raise ValueError("Unvergrößertes Originalbild benötigt seine gesicherten Darstellungsgrenzen")
    if receipt.get("content_sha256") != entry.get("sha256") or receipt.get("source_sha256") != source_sha256:
        raise ValueError("Original-Bildgrößen gehören zu einem anderen Original- oder Bildstand")
    if receipt.get("catalogue_sha256") != catalogue_sha256 or not catalogue_sha256:
        raise ValueError("Original-Bildgrößen besitzen keinen eigenen Positionsnachweis")
    placements = page_display_placements(receipt, page)
    maximum = placement_bounds(placements)
    responsive = {}
    for viewport in (390, 1440):
        measured = [value for value in placements if value.get("viewport") == viewport]
        if measured:
            bounds = placement_bounds(measured)
            if bounds != maximum:
                responsive[str(viewport)] = list(bounds)
    return maximum, responsive


def original_display_bounds(review, original, entry):
    return original_display_limits(original_display_page(review, original), entry)[0]
