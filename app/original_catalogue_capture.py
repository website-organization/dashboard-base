from app.build_artifact_records import artifact_records
from app.original_catalogue_catalogs import catalogue_catalog_states
from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_lightboxes import catalogue_lightbox_states
from app.original_catalogue_resources import catalogue_archived_responses
from app.original_catalogue_sliders import catalogue_slider_states
from app.source_capture_policy import capture_observation_kind, collects_function_intent, comparison_finding_kinds
from app.source_catalog_contract import catalog_controls
from app.source_catalog_observations import catalog_observation_policy
from app.source_function_inventory import inventory_digest
from app.source_interaction_observations import catalogue_interaction_states
from app.source_resource_inventory import original_resource_index
from app.source_resource_preparation import captured_original_resources


def original_catalogue_context(review):
    source = review.get("source")
    if not isinstance(source, dict) or not isinstance(source.get("pages"), list) or not source["pages"]:
        raise ValueError("Originalpositionsbestand benötigt die vollständigen erfassten Originalseiten")
    digest = inventory_digest(source)
    if review.get("original_snapshot", {}).get("source_sha256") != digest:
        raise ValueError("Originalpositionsbestand benötigt den aktuellen gesicherten Originalstand")
    audit, resources = review.get("original_audit", {}), review.get("original_resources", {})
    if audit.get("complete") is not True or audit.get("source_sha256") != digest:
        raise ValueError("Originalpositionsbestand benötigt die vollständigen aktuellen Originalbrowser-Aufnahmen")
    if resources.get("coverage_complete") is not True or resources.get("source_sha256") != digest:
        raise ValueError("Originalpositionsbestand benötigt die vollständig abgearbeiteten aktuellen Originaldateien")
    index = original_resource_index(source, review.get("original_dependencies", []))
    if resources.get("index") != index or set(resources.get("responses", {})) != {entry["url"] for entry in index}:
        raise ValueError("Originalpositionsbestand benötigt jede referenzierte Originaldatei mit vollständiger Herkunft")
    expected = {str(index) for index in range(len(source["pages"]))}
    if set(audit.get("pages", {})) != expected:
        raise ValueError("Originalpositionsbestand enthält fehlende oder fremde Originalbrowser-Seiten")
    return source, digest, audit, resources


def capture_original_catalogue(review, build_id):
    source, digest, audit, resources = original_catalogue_context(review)
    captured = captured_original_resources(build_id, digest, resources["responses"])
    for url, response in resources["responses"].items():
        if response.get("status") == "CAPTURED":
            if url not in captured or any(response.get(key) != captured[url][key] for key in ["final_url", "sha256", "bytes", "content_type"]):
                raise ValueError("Originalpositionsbestand enthält eine fehlende oder veränderte gesicherte Originaldatei")
        elif response.get("status") != "UNAVAILABLE" or not response.get("reason") or not response.get("checked_at"):
            raise ValueError("Originalpositionsbestand benötigt einen konkreten Befund für die unerreichbare Originaldatei")
    catalogue = OriginalCatalogue()
    catalogue.source_inventory(source)
    for index, page in enumerate(source["pages"]):
        catalogue.source_page(page, index)
        rows = artifact_records("views", build_id, source_sha256=digest, page_index=index)
        summary = audit["pages"][str(index)]
        if (
            summary.get("capture_scope") != "FUNCTION_INTENT"
            and catalog_controls(page)
            and summary.get("catalog_policy") != catalog_observation_policy
        ):
            raise ValueError("Originalpositionsbestand benötigt tatsächlich aufgeklappte vollständige Produktzustände")
        if [row.width for row in rows] != [1440, 390] or inventory_digest([row.proof for row in rows]) != summary.get("evidence_sha256"):
            raise ValueError("Originalpositionsbestand benötigt unveränderte eigene Desktop- und Mobilnachweise")
        for row in rows:
            if row.proof.get("audit_id") != summary.get("capture_id") or row.proof.get("document_sha256") != page.get("document_sha256"):
                raise ValueError("Originalposition verweist auf einen anderen ursprünglichen Dokumentstand")
            if row.screenshot_sha256 != row.proof["view"]["screenshot"]["sha256"]:
                raise ValueError("Originalposition besitzt keinen passenden Bildnachweis")
            catalogue.rendered_view(index, row.width, row.proof["view"]["document"], page["url"])
            catalogue_slider_states(catalogue, index, row.width, row.proof["view"])
            catalogue_lightbox_states(catalogue, index, row.width, row.proof["view"])
            catalogue_catalog_states(catalogue, index, row.width, row.proof["view"])
            catalogue_interaction_states(catalogue, index, row.width, row.proof["view"])
        for position, value in enumerate(summary["findings"]):
            if collects_function_intent(review) and (
                value.get("kind") in comparison_finding_kinds or capture_observation_kind(value.get("kind", ""))
            ):
                continue
            catalogue.finding(index, position, value)
    for entry in resources.get("index", []):
        response = resources["responses"].get(entry["url"])
        if not response or response.get("status") not in {"CAPTURED", "UNAVAILABLE"}:
            raise ValueError("Originalposition benötigt ihre tatsächlich gesicherte oder nachweislich unerreichbare Originaldatei")
        catalogue.resource(entry, response)
    catalogue_archived_responses(catalogue, review, build_id, digest)
    return {
        **catalogue.result(),
        "source_sha256": digest,
        "audit_sha256": inventory_digest(audit),
        "resources_sha256": inventory_digest(resources),
        "pages": len(source["pages"]),
        "limitations": audit.get("limitations", []),
    }
