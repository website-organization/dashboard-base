from datetime import UTC, datetime

from app.agent_apply import apply_agent_response
from app.agent_generation import requested_changes
from app.generation_downloads import generation_downloads
from app.generation_retry_pages import batch_failure, completed_batch, retry_batch_feedback
from app.generation_scope import batch_context, generation_paths, pending_generation
from app.pipeline_round_actions import record_round_finding, round_failures
from app.source_brief import compact_source
from app.source_generation_hints import generation_text_hints
from app.source_routes import page_routes
from app.website_form_transfer import transferred_source


def source_batch(progress, start, end, source=None):
    source = transferred_source(progress) if source is None else source
    routes = page_routes(source)
    selected = [generation_text_hints(progress.state, page, index) for index, page in enumerate(source["pages"][start:end], start)]
    paths = generation_paths(progress.state, start, end, source)
    return {
        **progress.brief,
        "original_website": compact_source({**source, "pages": selected}),
        "page_routes": routes,
        "media_plan": progress.state.get("media_plan", []),
        "media_library": progress.state.get("media_library", []),
        "source_downloads": generation_downloads(progress.state, selected),
        "text_section_policy": progress.state.get("text_section_policy"),
        "generation_batch": {"start": start, "end": end, "total": len(source["pages"]), "paths": paths},
        "task": "Erstelle nur die HTML-Seiten dieses Abschnitts und gemeinsame CSS-/TypeScript-Dateien. "
        "Erhalte alle vorhandenen Seiten und Medienpläne. Verwende das bestehende Design, sobald Dateien vorhanden sind. "
        "Weitere Seiten aus page_routes folgen in eigenen Abschnitten. Entferne keine noch nicht bearbeiteten Linkziele.",
    }


def generate_batches(progress, workspace, snapshot, feedback=None):
    total = len(progress.state["source"]["pages"])
    if feedback and not progress.state.get("generation_feedback"):
        progress.save("GENERATING", generation_feedback=feedback)
    while pending_generation(progress.state):
        source = transferred_source(progress)
        context = batch_context(progress.state, source)
        start, end = context["start"], context["end"]
        cursor = progress.state.get("generation_next_page") or 0
        following = max(cursor, end)
        progress.verify()
        brief = source_batch(progress, start, end, source)
        previous = retry_batch_feedback(progress.state, source, context) or progress.state.get("generation_feedback")
        if previous:
            previous_paths = previous.get("generation_batch", {}).get("paths", [])
            issues = [
                issue for issue in previous.get("issues", []) if issue.get("path") not in previous_paths or issue.get("path") in context["paths"]
            ]
            brief["validation_feedback"] = {**previous, "generation_batch": context, "issues": issues}
            brief["task"] += " Korrigiere den gemeldeten Fehler ausschließlich innerhalb dieses Abschnitts."
        response = None
        try:
            response = requested_changes(progress, workspace, brief, None)
            deleted = set(response["delete"])
            plan = apply_agent_response(workspace, source, response)
        except round_failures as error:
            failure = batch_failure(progress, source, context, error)
            record_round_finding(progress, 2, "generation_batch", failure)
            progress.save(
                "GENERATING",
                generation_next_page=following,
                response=snapshot(workspace, progress.state["base_names"]),
            )
            continue
        combined = {entry["path"]: entry for entry in progress.state.get("media_plan", []) if entry["path"] not in deleted}
        combined.update({entry["path"]: entry for entry in plan})
        limits = {}
        if progress.state.get("generation_batch_restore_limit") is not None:
            limits = {"generation_batch_limit": progress.state["generation_batch_restore_limit"], "generation_batch_restore_limit": None}
        progress.save(
            "GENERATED" if end == total else "GENERATING",
            response=snapshot(workspace, progress.state["base_names"]),
            media_plan=list(combined.values()),
            generation_next_page=following,
            generation_feedback=progress.state.get("generation_feedback") if following < total else None,
            generation_failed_pages=completed_batch(progress, source, context),
            generation_repair_round=0,
            repair_round=0,
            feedback=None,
            validation_error=None,
            generated_at=datetime.now(UTC).isoformat(),
            **limits,
        )
