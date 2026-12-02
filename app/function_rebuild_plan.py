from app.rebuild_generation_plan import rebuild_generation_plan
from app.source_routes import page_routes
from app.website_planning_handoff import website_planning_handoff


def function_rebuild_plan(review, page_index):
    if review.get("update_plan"):
        page = review["source"]["pages"][page_index]
        path = page_routes(review["source"])[page["url"]]
        own = next((entry for entry in review["update_plan"]["pages"] if entry["path"] == path), None)
        plan = {"plan": own, "shared_changes": review["update_plan"].get("shared_changes", [])}
    else:
        plan = rebuild_generation_plan(review, page_index)
        plan = {**plan, **website_planning_handoff(review)}
    failure = review.get("function_planning_corrections", {}).get(str(page_index))
    if not failure:
        return plan
    return {
        **(plan or {}),
        "previous_browser_findings": failure,
        "test_plan_correction": "Prüfe die bisherigen Selektoren, Zustandsannahmen und Prüfschritte gegen die tatsächlichen Website-Dateien "
        "und den aktuellen Nachbauplan. Korrigiere fehlerhafte Prüfschritte ebenso wie fehlende Abdeckung. Schwäche keine belegten "
        "Besucheranforderungen ab und erkläre einen Website-Fehler nicht durch Entfernen der erforderlichen Prüfung für bestanden.",
    }
