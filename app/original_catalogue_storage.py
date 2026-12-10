import copy
import json
from collections import Counter

from app.build_artifact_records import artifact_records, save_artifact_record
from app.database import database
from app.original_catalogue_capture import capture_original_catalogue, original_catalogue_context
from app.source_capture_policy import collected_original_catalogue, collects_function_intent
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable


def original_catalogue_summary(catalogue):
    return {
        **copy.deepcopy({key: value for key, value in catalogue.items() if key != "items"}),
        "sha256": inventory_digest(catalogue),
        "items": len(catalogue["items"]),
        "kinds": dict(sorted(Counter(item["kind"] for item in catalogue["items"]).items())),
    }


def load_original_catalogue(review, build_id):
    _, source, audit, resources = original_catalogue_context(review)
    summary = review.get("original_catalogue", {})
    row = next(iter(artifact_records("catalogues", build_id, source_sha256=source, catalogue_sha256=summary.get("sha256"))), None)
    if row is None or original_catalogue_summary(row.catalogue) != summary:
        raise ValueError("Gesicherter Originalpositionsbestand fehlt oder wurde nach seiner Erfassung verändert")
    if row.catalogue["audit_sha256"] != inventory_digest(audit) or row.catalogue["resources_sha256"] != inventory_digest(resources):
        raise ValueError("Gesicherter Originalpositionsbestand gehört zu einem anderen Browser- oder Dateinachweis")
    integrity = [item["source"] for item in row.catalogue["items"] if item["kind"] == "ARCHIVE_INTEGRITY"]
    if (
        len(integrity) != 1
        or type(integrity[0].get("policy")) is not int
        or integrity[0]["policy"] != 1
        or integrity[0].get("source_sha256") != source
        or integrity[0].get("all_initial_responses_preserved") is not True
    ):
        raise ValueError(
            "Originalpositionsbestand benötigt den aktuellen Integritätsnachweis; Originalsicherung und Positionsabgleich erneut durchführen"
        )
    return collected_original_catalogue(row.catalogue) if collects_function_intent(review) else row.catalogue


def prepare_original_catalogue(progress):
    try:
        _, source, audit, resources = original_catalogue_context(progress.state)
        summary = progress.state.get("original_catalogue", {})
        identity = {"source_sha256": source, "audit_sha256": inventory_digest(audit), "resources_sha256": inventory_digest(resources)}
        if summary and all(summary.get(key) == value for key, value in identity.items()):
            return load_original_catalogue(progress.state, progress.build_id)
        progress.save("ORIGINAL_CATALOGUING")
        catalogue = capture_original_catalogue(progress.state, progress.build_id)
        if len(json.dumps(catalogue, ensure_ascii=True).encode()) > 64 * 1024 * 1024:
            raise ValueError("Originalpositionsbestand überschreitet seine gesicherte Größenbegrenzung")
        summary = original_catalogue_summary(catalogue)
        existing = next(
            iter(artifact_records("catalogues", progress.build_id, source_sha256=catalogue["source_sha256"], catalogue_sha256=summary["sha256"])),
            None,
        )
        if existing is None:
            save_artifact_record(
                "catalogues", progress.build_id, source_sha256=catalogue["source_sha256"], catalogue_sha256=summary["sha256"], catalogue=catalogue
            )
        elif existing.catalogue != catalogue:
            raise ValueError("Originalpositionsbestand besitzt widersprüchliche Inhalte zur gleichen Prüfsumme")
        progress.save("ORIGINAL_CATALOGUED", original_catalogue=summary)
        return catalogue
    except (ValueError, TypeError, KeyError) as error:
        database.session.rollback()
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="original_positions")
        raise SourceFunctionUnavailable("Originalpositionsbestand benötigt eine Klärung: " + str(error)) from error
