from app.agent_errors import CodexExecutionError
from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild
from app.panorama_authentic_selection import authentic_panorama_variants
from app.panorama_prepared_cache import prepared_panorama_ready
from app.panorama_projection import panorama_original_faces
from app.panorama_quality_assets import apply_panorama_quality
from app.panorama_quality_batch import audit_panorama_outputs
from app.panorama_quality_output import panorama_output, panorama_output_receipt
from app.panorama_quality_readings import panorama_quality_policy, read_panorama_sources, source_panorama_assessment
from app.panorama_quality_repair import repair_panorama_outputs
from app.panorama_reference_cache import original_panorama_record
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable


def prepare_panorama_quality(progress, workspace):
    faces = panorama_original_faces(progress.state["source"])
    if not faces:
        return
    if prepared_panorama_ready(progress, workspace, faces):
        progress.save("PANO_QUALITY_READY", panorama_quality={**progress.state["panorama_quality"], "reused": True})
        return
    progress.save(
        "PANORAMA_QUALITY",
        panorama_quality={"policy": panorama_quality_policy, "total": len(faces), "ready": 0, "reviewed": 0, "blocked": 0, "items": []},
    )
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    library = {entry["url"]: entry for entry in progress.state.get("media_library", []) if entry.get("quality") == "ORIGINAL_PROJECTION"}
    entries, results, variants = {}, {}, {}
    for url, geometry in faces.items():
        media = library.get(url)
        record = original_panorama_record(customer_id, media.get("source_sha256"), geometry["size"]) if media else None
        if record is None:
            raise MediaUnavailable("Panorama-Bildprüfung benötigt die eigene unveränderte originale Referenz")
        entries[record.sha256] = {
            "source_sha256": record.sha256,
            "source_url": url,
            "content": record.content,
            "size": [geometry["size"]] * 2,
            "panorama_restore": True,
        }

    def publish(readings):
        items = []
        for url in faces:
            digest = library[url]["source_sha256"]
            completed = results.get(url)
            items.append({"url": url, "source_sha256": digest, "readings": readings[digest], **(completed or {"status": "PENDING"})})
        value = {
            "policy": panorama_quality_policy,
            "source_sha256": inventory_digest(progress.state["source"]),
            "total": len(faces),
            "reviewed": sum(len(item["readings"]) == 2 for item in items),
            "ready": sum(item["status"] == "PASSED" for item in items),
            "blocked": sum(item["status"] == "BLOCKED" for item in items),
            "items": items,
        }
        progress.save("PANORAMA_QUALITY", panorama_quality=value)

    readings = read_panorama_sources(progress, customer_id, entries, publish)
    variants = authentic_panorama_variants(progress, customer_id, entries, library, readings)
    outputs, prepared, rejected = {}, {}, {}
    for url, geometry in faces.items():
        entry = entries[library[url]["source_sha256"]]
        identity = inventory_digest({"source_sha256": entry["source_sha256"], "geometry": geometry})
        try:
            if identity in rejected:
                raise MediaUnavailable(rejected[identity])
            if url in variants:
                variant = variants[url]
                output = panorama_output(
                    progress, customer_id, variant["entry"], variant["geometry"], source_panorama_assessment(variant["readings"]), variant["readings"]
                )
                outputs[url] = {**output, "authentic_variant": variant["receipt"]}
                continue
            assessment = source_panorama_assessment(readings[entry["source_sha256"]])
            if identity not in prepared:
                if assessment["decision"] == "RESTORE":
                    progress.save("PANO_RESTORATION")
                prepared[identity] = panorama_output(progress, customer_id, entry, geometry, assessment, readings[entry["source_sha256"]])
            outputs[url] = prepared[identity]
        except (MediaUnavailable, SourceFunctionUnavailable, CodexExecutionError) as error:
            database.session.rollback()
            rejected[identity] = str(error)[:2000]
            results[url] = {"status": "BLOCKED", "reason": str(error)[:2000]}
        publish(readings)
    audit_panorama_outputs(progress, customer_id, outputs)
    repairs = repair_panorama_outputs(progress, customer_id, entries, faces, library, readings, outputs, results)
    publish(readings)
    audit_panorama_outputs(progress, customer_id, repairs)
    for url, output in outputs.items():
        try:
            receipt = panorama_output_receipt(customer_id, output["identity"])
            if "authentic_variant" in output:
                receipt = {**receipt, "authentic_variant": output["authentic_variant"]}
            apply_panorama_quality(progress, workspace, library[url], output["metadata"], output["content"], receipt)
            results[url] = {"status": "PASSED", "output_sha256": output["metadata"]["sha256"], "receipt": receipt}
        except (MediaUnavailable, SourceFunctionUnavailable, CodexExecutionError) as error:
            database.session.rollback()
            results[url] = {"status": "BLOCKED", "reason": str(error)[:2000]}
        publish(readings)
    blocked = [item for item in progress.state["panorama_quality"]["items"] if item["status"] == "BLOCKED"]
    if blocked:
        reason = f"{len(blocked)}/{len(faces)} Panoramaflächen benötigen eine Klärung. " + "; ".join(
            item["url"] + ": " + item["reason"] for item in blocked
        )
        progress.save("SOURCE_REVIEW", source_review=reason[:2000], source_review_step="panorama_quality")
        raise SourceFunctionUnavailable(reason[:2000])
    progress.save("PANO_QUALITY_READY", source_review=None, source_review_step=None, source_image_failure=None)
