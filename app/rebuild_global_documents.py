import hashlib

from app.assessment_document_bundle import document_json
from app.rebuild_archive_tables import compact_global_archive_references, record_table
from app.rebuild_map_strings import compact_map_evidence_strings, minimum_map_request
from app.rebuild_plan_blockers import rebuild_review_blockers
from app.rebuild_prompt import compact_rebuild_context
from app.shared_file_materials import verified_delivery_hashes
from app.shared_file_prompt import compact_shared_file_reviews, reviewed_file_prompt
from app.source_function_inventory import inventory_digest


def reference_document(documents, value):
    text = document_json(value).decode("ascii")
    identifier = hashlib.sha256(document_json({"literal": text})).hexdigest()
    documents[identifier] = text
    return identifier


def global_text_delivery(context, documents, records):
    confirmed = verified_delivery_hashes.get()
    if not confirmed:
        return {}
    pages = {record["page_index"]: record["input_sha256"] for record in records}
    result = []
    for entry in context.get("text_delivery", []):
        page = entry["source_page"]
        if page in pages and confirmed.get((pages[page], page)) == inventory_digest(entry):
            summary = {key: value for key, value in entry.items() if key not in {"ordered_positions", "position_coverage", "original_structure"}}
            result.append({**summary, "position_document": reference_document(documents, entry)})
        else:
            result.append(entry)
    return {"text_delivery": result} if result else {}


def compact_global_materials(original, documents):
    materials = original["prepared_materials"]
    archived = ("components", "original_resource_texts", "preview_form_service", "prepared_text_formatting")
    referenced = {key: {"source_document": reference_document(documents, materials[key])} for key in archived if key in materials}
    return {
        **materials,
        **referenced,
        "verified_material_documents": (
            "Diese vollständigen Begleitdokumente gehören zu den bereits unabhängig freigegebenen Seiten und unveränderten "
            "Komponenten. Die globale Prüfung behandelt deren Zuordnung, den gemeinsamen Vertrag und Widersprüche. "
            "Lies bei einem Konflikt oder einer konkreten Integrationsfrage das betreffende source_document. "
            "Alle Archivpositionen, die vollständige Liste der vorbereiteten Pfade und die Download-Zuordnung stehen direkt im Auftrag."
        ),
    }


def compact_global_dependencies(columns):
    shared = ("build_id", "source_sha256", "status", "review")
    first = columns[0]
    common = {key: first[key] for key in shared if all(row[key] == first[key] for row in columns)}
    rows = [{key: value for key, value in row.items() if key not in common} for row in columns]
    if [{**row, **common} for row in rows] != columns:
        raise ValueError("Gemeinsame Abnahme verändert die bereits bestätigten Einzelpläne")
    table = record_table(rows)
    return {
        "verified_dependency_plans": table or rows,
        "verified_dependency_common": common,
        "verified_dependency_format": (
            "verified_dependency_plans enthält für jede Seite einen eigenen Freigabedatensatz. Bei fields/rows ordne die Spalten "
            "in derselben Reihenfolge zu. verified_dependency_common ergänzt exakt dieselben Felder jeder einzelnen Zeile."
        ),
    }


def planning_evidence_prompt(context):
    original, documents = reviewed_file_prompt(context, compact_rebuild_context(context))
    records = context.get("verified_dependency_plans", [])
    if context.get("page_index") is not None or not records or len(document_json(records)) <= 1048576:
        original = compact_map_evidence_strings(original, general_page=context.get("page_index") is not None)
        if original.get("original_map_menus") and len(document_json(original)) >= minimum_map_request:
            return compact_shared_file_reviews(original, documents)
        return original, documents
    references = []
    for record in records:
        plan = record["plan"]
        if record["status"] != "READY" or plan["blockers"] or rebuild_review_blockers(record["review"]):
            raise ValueError("Gesamtplanung benötigt unabhängig freigegebene Seitenpläne")
        if plan["page_index"] != record["page_index"] or record["plan_sha256"] != inventory_digest(plan):
            raise ValueError("Ein freigegebener Seitenplan stimmt nicht mit seiner zugeordneten Seite oder Prüfsumme überein")
        identifier = reference_document(documents, plan)
        references.append({**record, "plan": {"source_document": identifier, "overview": plan["overview"]}})
    result = {
        **original,
        **global_text_delivery(context, documents, records),
        "verified_dependency_plans": references,
        "verified_plan_documents": (
            "Jeder Eintrag enthält den Seitenpfad, die vollständige unabhängige Bewertung, den Überblick und die Herkunft des freigegebenen Plans. "
            "plan.source_document verweist auf dessen vollständigen unveränderten JSON-Wortlaut. Prüfe die Zuordnung aller Seiten, die Übergänge "
            "und alle globalen Archivpositionen. Lies den jeweiligen Plan bei offenen Zuordnungen, konkreten Integrationsfragen oder "
            "Widersprüchen über read_source_documents. position_document enthält wortgetreu die in dieser Seite geprüften Textpositionen, "
            "Herkunftsstellen und Abschnittsgrenzen. Ziele und Fortsetzungspfade bleiben direkt aufgeführt. Globale Archivpositionen und ihre "
            "Zuordnung sind vollständig zu prüfen."
        ),
    }
    routes = original.get("related_original_pages", [])
    if original.get("archive_table_policy") != 1 or (
        len(routes) != len(records) or {row["page_index"] for row in routes} != {row["page_index"] for row in records}
    ):
        return result, documents
    compact_refs = [{**row, "plan": {"source_document": row["plan"]["source_document"]}} for row in references]
    path_table = record_table(routes)
    result, documents = compact_shared_file_reviews(result, documents)
    return {
        **compact_global_archive_references(result),
        **compact_global_dependencies(compact_refs),
        **(
            {"related_original_pages": path_table, "related_page_format": "fields/rows ordnet jede vollständige Originalroute zu."}
            if path_table
            else {}
        ),
        "prepared_materials": compact_global_materials(original, documents),
    }, documents
