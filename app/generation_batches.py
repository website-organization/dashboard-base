from datetime import UTC, datetime

from app.agent_apply import apply_agent_response
from app.agent_generation import requested_changes
from app.source_brief import compact_source
from app.source_routes import page_routes

generation_batch_size = 12


def source_batch(progress, start, end):
    source = progress.state["source"]
    routes = page_routes(source)
    selected = source["pages"][start:end]
    return {
        **progress.brief,
        "original_website": compact_source({**source, "pages": selected}),
        "page_routes": routes,
        "media_plan": progress.state.get("media_plan", []),
        "generation_batch": {"start": start, "end": end, "total": len(source["pages"]), "paths": [routes[page["url"]] for page in selected]},
        "task": "Erstelle nur die HTML-Seiten dieses Abschnitts und gemeinsame CSS-/TypeScript-Dateien. "
        "Erhalte alle vorhandenen Seiten und Medienpläne. Verwende das bestehende Design, sobald Dateien vorhanden sind. "
        "Weitere Seiten aus page_routes folgen in eigenen Abschnitten. Entferne keine noch nicht bearbeiteten Linkziele.",
    }


def generate_batches(progress, workspace, snapshot):
    source = progress.state["source"]
    total = len(source["pages"])
    start = progress.state.get("generation_next_page", 0)
    while start < total:
        end = min(start + generation_batch_size, total)
        progress.verify()
        response = requested_changes(progress, workspace, source_batch(progress, start, end), None)
        deleted = set(response["delete"])
        plan = apply_agent_response(workspace, source, response)
        combined = {entry["path"]: entry for entry in progress.state.get("media_plan", []) if entry["path"] not in deleted}
        combined.update({entry["path"]: entry for entry in plan})
        progress.save(
            "GENERATED" if end == total else "GENERATING",
            response=snapshot(workspace, progress.state["base_names"]),
            media_plan=list(combined.values()),
            generation_next_page=end,
            feedback=None,
            validation_error=None,
            generated_at=datetime.now(UTC).isoformat(),
        )
        start = end
