from app.agent_errors import CodexExecutionError
from app.database import database
from app.media_process import MediaUnavailable
from app.panorama_quality_output import panorama_output, panorama_output_assessment
from app.panorama_quality_readings import source_panorama_assessment
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable


def repair_panorama_outputs(progress, customer_id, entries, faces, library, readings, outputs, results):
    repairs, prepared, failed = {}, {}, {}
    for url, output in list(outputs.items()):
        identity = output["identity"]
        key = inventory_digest({"source_sha256": identity["original_sha256"], "geometry": faces[url]})
        try:
            _, quality = panorama_output_assessment(customer_id, identity)
            source = source_panorama_assessment(readings[identity["original_sha256"]])
            photographic = {source["kind"], quality["kind"]} <= {"PHOTO", "PORTRAIT", "BANNER", "OTHER"}
            if quality["decision"] != "RESTORE" or source["decision"] != "KEEP" or not photographic:
                continue
            if identity["selected_sha256"] != identity["original_sha256"]:
                continue
            if key in failed:
                raise MediaUnavailable(failed[key])
            if key not in prepared:
                progress.save("PANO_RESTORATION")
                entry = entries[library[url]["source_sha256"]]
                prepared[key] = panorama_output(
                    progress, customer_id, entry, faces[url], {"decision": "RESTORE", "kind": "PHOTO"}, readings[entry["source_sha256"]]
                )
            repairs[url] = prepared[key]
        except (MediaUnavailable, SourceFunctionUnavailable, CodexExecutionError) as error:
            database.session.rollback()
            failed[key] = str(error)[:2000]
            results[url] = {"status": "BLOCKED", "reason": str(error)[:2000]}
            outputs.pop(url)
    outputs.update(repairs)
    return repairs
