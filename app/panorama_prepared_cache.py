import hashlib

from app.database import database
from app.image_quality_cache import assess_images, image_dimensions, image_quality_policy
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild, WebsiteImageQuality
from app.panorama_authentic_reference import original_panorama_reference
from app.panorama_projection import panorama_projection_policy
from app.panorama_quality_output import panorama_output_policy, panorama_output_receipt
from app.panorama_quality_readings import panorama_quality_policy, panorama_readings, source_panorama_assessment
from app.panorama_reference_cache import original_panorama_record
from app.source_function_inventory import inventory_digest


def prepared_panorama_ready(progress, workspace, faces):
    state = progress.state
    saved = state.get("panorama_quality", {})
    if saved.get("policy") != panorama_quality_policy or saved.get("source_sha256") != inventory_digest(state["source"]):
        return False
    if saved.get("ready") != len(faces) or saved.get("blocked") or {entry.get("url") for entry in saved.get("items", [])} != set(faces):
        return False
    library = {entry["url"]: entry for entry in state.get("media_library", []) if entry.get("quality") == "ORIGINAL_PROJECTION"}
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    try:
        progress.verify()
        for url, geometry in faces.items():
            entry = library[url]
            original = original_panorama_record(customer_id, entry.get("source_sha256"), geometry["size"])
            asset = database.session.query(WebsiteAsset).filter_by(build_id=progress.build_id, path=entry["path"]).one_or_none()
            if original is None or asset is None or asset.content is None:
                return False
            if asset.sha256 != entry["sha256"] or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
                return False
            if (
                asset.source_url != url
                or asset.source_sha256 != entry["source_sha256"]
                or (workspace.site / entry["path"]).read_bytes() != asset.content
            ):
                return False
            if list(image_dimensions(asset.content)) != [entry["width"], entry["height"]]:
                return False
            receipt = entry["panorama_quality"]
            output = database.session.get(WebsiteImageQuality, (customer_id, receipt["identity"], panorama_output_policy))
            if output is None or output.sha256 != receipt["assessment_sha256"]:
                return False
            identity = output.assessment["identity"]
            current = panorama_output_receipt(customer_id, identity)
            if current != {key: receipt[key] for key in ("identity", "assessment_sha256")}:
                return False
            if identity.get("output_sha256") != asset.sha256 or identity.get("size") != [entry["width"], entry["height"]]:
                return False
            if receipt.get("authentic_variant"):
                continue
            native = {"source_sha256": original.sha256, "content": original.content, "size": [geometry["size"]] * 2, "panorama_restore": True}
            readings = panorama_readings(customer_id, native)
            assessment = source_panorama_assessment(readings)
            selected = original.sha256
            if assessment["decision"] == "RESTORE":
                if database.session.get(WebsiteImageQuality, (customer_id, original.sha256, image_quality_policy)) is None:
                    return False
                restored = assess_images(progress, [native])[original.sha256]
                selected = restored.sha256
            expected = {
                "version": 1,
                "original_sha256": original.sha256,
                "selected_sha256": selected,
                "source_readings": inventory_digest(readings),
                "geometry": geometry,
                "projection_policy": panorama_projection_policy,
                "output_sha256": asset.sha256,
                "size": [entry["width"], entry["height"]],
            }
            if identity != expected:
                return False
        checked = set()
        for page in state["source"]["pages"]:
            for tour in page.get("panoramas", []):
                for scene in tour["scenes"]:
                    key = tuple(scene["faces"])
                    if key in checked or not any(library[url].get("panorama_quality", {}).get("authentic_variant") for url in key):
                        continue
                    images, _ = original_panorama_reference(customer_id, state["source"], scene, state["media_library"], maximum_size=1)
                    for image in images:
                        image.close()
                    checked.add(key)
        return True
    except (MediaUnavailable, ValueError, KeyError, TypeError, OSError):
        return False
