from app.original_catalogue_storage import load_original_catalogue
from app.source_original_display import original_placement_bounds


def catalog_display_positions(catalogue):
    result = {}
    for item in catalogue["items"]:
        if item["kind"] != "RENDERED_MEDIA":
            continue
        for origin in item["origins"]:
            if origin.get("field") == "media" and str(origin.get("state", "")).startswith("catalog-view-"):
                key = origin["page"], origin["control"], origin["position"], origin["width"]
                if key in result:
                    raise ValueError("Katalogbild besitzt widersprüchliche Messungen an einer Originalposition")
                result[key] = item["source"], item["id"], origin["state"]
    return result


def load_catalog_display_positions(review, build_id, catalogue=None):
    from app.update_baseline import baseline_evidence_build

    if review.get("source_intent_policy") == 1:
        return None

    if previous := baseline_evidence_build(review, build_id):
        return load_catalog_display_positions(previous.review, previous.id)
    if review.get("original_catalogue") and any(asset.get("quality") == "ORIGINAL_SIZE" for asset in review.get("media_library", [])):
        return catalog_display_positions(load_original_catalogue(review, build_id) if catalogue is None else catalogue)
    return None


def catalog_image_bounds(asset, page, state, index, url, positions):
    receipt = asset.get("original_display")
    if positions is None:
        width, height = original_placement_bounds(receipt, page)
        return {"maxWidth": width, "maxHeight": height}
    if not isinstance(receipt, dict) or not isinstance(receipt.get("placements"), list) or receipt.get("content_sha256") != asset["sha256"]:
        raise ValueError("Katalogbild benötigt seinen eigenen gültigen Größen- und Bildnachweis")
    measured = []
    for viewport in (390, 1440):
        observation = positions.get((page, state["id"], index, viewport))
        if observation is None:
            raise ValueError("Katalogbild benötigt die gesicherte eigene Kategorie, Produktposition und Ansichtsbreite")
        media, identifier, view = observation
        size = [media["width"], media["height"]]
        if media["url"] != url or any(type(value) is not int or value <= 0 for value in size):
            raise ValueError("Katalogbild benötigt die ursprüngliche Bildadresse und sichtbare Maße")
        placement = {"page": page, "viewport": viewport, "width": size[0], "height": size[1], "position": identifier, "state": view}
        if placement not in receipt["placements"]:
            raise ValueError("Katalogbild stimmt nicht mit seinem eigenen Bild- und Positionsnachweis überein")
        measured.append(size)
    mobile, desktop = measured
    limits = {"maxWidth": desktop[0], "maxHeight": desktop[1]}
    if mobile != desktop:
        limits["mobileSize"] = mobile
    return limits
