from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_form_materials import planning_form_materials
from app.rebuild_plan_execution import current_rebuild_contexts
from app.rebuild_plan_order import rebuild_scope_order, remember_verified_rebuild_plan
from app.rebuild_plan_storage import load_rebuild_record
from app.source_function_forms import function_form_identity
from app.source_function_inventory import inventory_digest


def validate_completed_rebuild_plan(review, build_id, materials=None):
    state = review.get("rebuild_plan", {})
    if (
        state.get("policy") != 1
        or type(state.get("policy")) is not int
        or state.get("status") not in {"APPROVED", "PLANNED"}
        or state.get("build_id") != build_id
    ):
        raise ValueError("Vollständiger gespeicherter Nachbauplan des eigenen Builds fehlt")
    saved_materials = state.get("materials")
    if not isinstance(saved_materials, dict) or state.get("materials_sha256") != inventory_digest(saved_materials):
        raise ValueError("Vorbereitete Originalmedien und Funktionsbausteine wurden seit der Nachbauplanung verändert")
    if materials is not None and materials != saved_materials:
        raise ValueError("Tatsächliche vorbereitete Medien oder Funktionsbausteine stimmen nicht mehr mit dem Nachbauplan überein")
    if saved_materials["form_backend"] != function_form_identity(review):
        raise ValueError("Freigegebener Formularserver wurde seit der Nachbauplanung verändert")
    if "preview_form_contracts" in saved_materials:
        current = planning_form_materials(review)
        if saved_materials["preview_form_contracts"] != current.get("preview_form_contracts"):
            raise ValueError("Der öffentliche Vorschau-Formularvertrag wurde seit der Nachbauplanung verändert")
    catalogue = load_original_catalogue(review, build_id)
    contexts = current_rebuild_contexts(review, catalogue, saved_materials)
    if any(state.get(key) != value for key, value in contexts.identity.items()):
        raise ValueError("Nachbauplan gehört zu einem anderen Original-, Browser- oder Prüfprogrammstand")
    if state.get("projection") != contexts.projection or state.get("projection_sha256") != inventory_digest(contexts.projection):
        raise ValueError("Nachbauplan enthält andere gerenderte Originalergänzungen als der gesicherte Bestand")
    expected = {"global", *(str(index) for index in range(len(contexts.source["pages"])))}
    if set(state.get("pages", {})) != expected or state.get("blocked_scopes") != 0 or state.get("total_scopes") != len(expected):
        raise ValueError("Nachbauplan enthält fehlende, fremde oder ungeklärte Originalbereiche")
    if state.get("failed_attempts"):
        raise ValueError("Nachbauplan enthält abgewiesene Teilprüfungen")
    if state.get("pending_dependencies"):
        raise ValueError("Nachbauplan wartet noch auf ungeprüfte abhängige Originalbereiche")
    for page_index in rebuild_scope_order(contexts):
        key = "global" if page_index is None else str(page_index)
        context = contexts.page(page_index)
        record = load_rebuild_record(build_id, context, state["pages"][key])
        if record is None or record["status"] not in {"READY", "PLANNED"}:
            raise ValueError("Originalbereich besitzt keine abgeschlossene belegte Nachbauentscheidung")
        remember_verified_rebuild_plan(contexts, context, record, build_id)
    return contexts
