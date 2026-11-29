from app.agent_assessment import assess_source_functions
from app.rebuild_global_documents import planning_evidence_prompt
from app.rebuild_incremental_candidate import incremental_candidate
from app.rebuild_plan_order import required_rebuild_pages
from app.rebuild_plan_patch import patch_plan, revision_schema
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_scope_progress import model_feedback, model_progress

revision_instructions = (
    "Überarbeite ausschließlich den vorhandenen vollständigen Nachbauplan. Erstelle keinen neuen Gesamtentwurf. "
    "Unbetroffene Entscheidungen, Texte, Layout und Listen bleiben unverändert erhalten. "
    "original enthält die aktuellen vollständigen Originalbelege; previous_plan den vorhandenen Plan mit aktualisierten Herkunftsverweisen. "
    "source_delta enthält tatsächliche Ergänzungen, Änderungen und entfernte Belege. Metadatenänderungen allein sind keine Umplanung. "
    "previous_pipeline_findings enthält zugeordnete Planungsbefunde; prüfe, welche konkrete bestehende Entscheidung tatsächlich falsch ist. "
    "Bei korrektem Plan und reinem Umsetzungsfehler bleibt changes leer; erläutere das in reason. "
    "Neue belegte Inhalte und geänderte Verfügbarkeit müssen im bestehenden Plan berücksichtigt werden. "
    "Abhängige Seitenpläne erfordern nur bei tatsächlichen Widersprüchen geänderte übergreifende Entscheidungen. "
    "Antworte mit reason und changes. Jeder Eintrag besitzt operation add/replace/remove, path als JSON-Pointer und value_json als JSON-Text. "
    "Bearbeite einzelne Einträge oder Felder, niemals ganze Planlisten. Bei remove ist value_json leer. "
    "Die Reihenfolge der Änderungen gilt unmittelbar; danach müssen sämtliche ursprünglichen Planfelder vorhanden bleiben. "
    "Erhalte alle korrekten Informationen und Funktionen; verändere weder Website-Dateien noch Prüfergebnisse."
)


def revise_rebuild_plan(context, previous, delta, images):
    original, documents = planning_evidence_prompt(context)
    prompt = {
        "instructions": revision_instructions,
        "original": original,
        "previous_plan": previous,
        "source_delta": delta,
        "previous_pipeline_findings": context.get("previous_pipeline_findings", []),
    }
    options = {"optional_documents": documents} if documents else {}
    for attempt in range(2):
        with model_progress(attempt + 1):
            response = assess_source_functions(prompt, revision_schema(), images, **options)
        try:
            plan = patch_plan(previous, response)
            validate_rebuild_plan(plan, context)
            return plan, {"reason": response["reason"], "changed_fields": [entry["path"] for entry in response["changes"]]}
        except (KeyError, TypeError, ValueError, IndexError) as error:
            model_feedback(error)
            if attempt:
                raise ValueError("Gezielte Planüberarbeitung bleibt ungültig: " + str(error)) from error
            prompt = {**prompt, "validation_feedback": str(error), "previous_response": response}
    raise ValueError("Gezielte Planüberarbeitung fehlt")


def incremental_rebuild_plan(progress, contexts, context, prior, images):
    if progress.state.get("pipeline", {}).get("round", 1) <= 1:
        return None
    dependencies = {index: contexts.verified_plans[index] for index in required_rebuild_pages(contexts, context["page_index"])}
    candidate = incremental_candidate(progress.build_id, context, prior, dependencies)
    if candidate is None:
        return None
    previous, delta = candidate
    summary = {name: len(values) for name, values in delta.items()}
    if not any(delta.values()) and not context.get("previous_pipeline_findings"):
        validate_rebuild_plan(previous, context)
        return previous, {"mode": "REUSED", "source_delta": summary, "changed_fields": []}
    plan, details = revise_rebuild_plan(context, previous, delta, images)
    return plan, {"mode": "REVISED" if details["changed_fields"] else "REVIEWED_UNCHANGED", "source_delta": summary, **details}
