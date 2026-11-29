import hashlib

from app.build_artifact_records import artifact_records
from app.source_audit_receipt import audit_screenshot
from app.source_function_inventory import inventory_digest
from app.source_model_labels import identification_words, inspect_texture_labels, model_prints_to_check, printed_model_evidence
from app.source_resource_storage import check_original_storage_limit, store_original_resource


def archive_visible_model_frames(progress, document, models, view, current, responses, checked_at, binding):
    expected = document.get("model_information", {}).get("name")
    assets = progress.state["linked_model_assets"]["resources"]
    printed = printed_model_evidence([assets[url] for url in models], progress.state, expected)
    if not model_prints_to_check(printed) or not view.get("model"):
        return None
    archive = inventory_digest({"rendered_model": binding})
    address = document["final_url"]
    frames = {}
    for phase, frame in zip(("initial", "rotated", "zoomed"), view["model"]["frames"][::2], strict=True):
        digest = frame["sha256"]
        image = audit_screenshot(responses, current, view["width"], frame, checked_at)
        entry = {"url": address, "final_url": address, "sha256": digest, "bytes": len(image), "key": digest, "content_type": "image/jpeg"}
        store_original_resource(progress.build_id, archive, entry, image)
        frames[phase] = digest
    check_original_storage_limit(progress.build_id)
    return frames


def prepare_visible_model_labels(progress, state):
    cache = state.setdefault("prints", {})
    for record in state["pages"].values():
        frames = record.get("visible_frames")
        if not frames or "visible_labels" in record:
            continue
        missing = set(frames.values()) - cache.keys()
        if missing:
            archive = inventory_digest({"rendered_model": record["binding"]})
            rows = [
                (
                    row.sha256,
                    row.content,
                )
                for row in [
                    row
                    for row in artifact_records("resources", progress.build_id)
                    if (row.build_id == progress.build_id) and (row.source_sha256 == archive) and (row.resource_key in missing)
                ]
            ]
            images = {digest: content for digest, content in rows}
            if images.keys() != missing or any(hashlib.sha256(content).hexdigest() != digest for digest, content in images.items()):
                raise ValueError("Die gespeicherte Modellansicht stimmt nicht mit dem Browserbefund überein")
            progress.verify()
            cache.update(inspect_texture_labels([images[digest] for digest in sorted(missing)]))
        report = {}
        for phase, digest in frames.items():
            row = cache[digest]
            first, second = row.get("first", {}), row.get("second", {})
            corroborated = {identification_words(text) for text in second.get("labels", [])}
            labels = [text for text in first.get("labels", []) if identification_words(text) in corroborated]
            report[phase] = {
                "frame_sha256": digest,
                "labels_read_twice": labels if first.get("uncertain") is False and second.get("uncertain") is False else [],
                "reading_complete": row.get("confirmed") is True,
            }
        record["visible_labels"] = report
        progress.save("SOURCE_RESOURCES", linked_model_browser=state)
