from datetime import UTC, datetime

from app.agent_apply import apply_agent_response
from app.agent_errors import CodexOutputLimit
from app.agent_generation import requested_changes
from app.generation_css import check_generation_css
from app.generation_downloads import generation_downloads
from app.generation_forms import check_generation_forms
from app.generation_scope import batch_context, generation_batch_size, generation_paths, pending_generation
from app.media_references import check_media_references
from app.source_brief import compact_source
from app.source_generation_hints import generation_text_hints
from app.source_routes import page_routes
from app.website_form_transfer import transferred_source
from app.website_validation import SiteValidationError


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


def batch_error(progress, context, error, response):
    feedback = {**error.feedback, "generation_batch": context}
    if response is not None:
        feedback["returned_paths"] = [entry["path"] for entry in response["files"]][:30]
        feedback["returned_file_count"] = len(response["files"])
    attempts = progress.state.get("generation_repair_round", 0)
    if attempts >= 2:
        progress.save("VALIDATION_FAILED", repair_round=2, generation_feedback=feedback, feedback=feedback, validation_error=feedback)
        raise SiteValidationError(feedback) from error
    limits = {}
    if context["end"] - context["start"] > 1 and any(issue.get("code") == "file-limits" for issue in feedback.get("issues", [])):
        limits = {
            "generation_batch_limit": 1,
            "generation_batch_restore_limit": progress.state.get("generation_batch_limit", generation_batch_size),
            "generation_validation_reductions": progress.state.get("generation_validation_reductions", 0) + 1,
        }
    progress.save("GENERATING", generation_feedback=feedback, generation_repair_round=attempts + 1, repair_round=0, **limits)


def generate_batches(progress, workspace, snapshot, feedback=None):
    total = len(progress.state["source"]["pages"])
    if feedback and not progress.state.get("generation_feedback"):
        progress.save("GENERATING", generation_feedback=feedback)
    while pending_generation(progress.state):
        source = transferred_source(progress)
        context = batch_context(progress.state, source)
        start, end = context["start"], context["end"]
        progress.verify()
        if progress.state.get("generation_repair_round", 0) >= 2 and progress.state.get("repair_round", 0) >= 2:
            raise SiteValidationError(progress.state["generation_feedback"])
        brief = source_batch(progress, start, end, source)
        if progress.state.get("generation_feedback"):
            previous = progress.state["generation_feedback"]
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
            check_generation_css(response)
            check_generation_forms(response, transferred_source(progress))
            missing = [path for path in context["paths"] if not (workspace.site / path).is_file() or not (workspace.site / path).stat().st_size]
            if missing:
                raise SiteValidationError({"step": "agent-output", "issues": [{"path": path, "code": "batch-page-missing"} for path in missing]})
            pending_media = {entry["path"] for entry in [*progress.state.get("media_plan", []), *plan] if entry["path"] not in deleted}
            check_media_references(workspace, pending_media=pending_media)
        except CodexOutputLimit:
            if end - start <= 1:
                raise
            progress.save(
                "GENERATING",
                generation_batch_limit=max(1, (end - start) // 2),
                generation_output_reductions=progress.state.get("generation_output_reductions", 0) + 1,
                generation_feedback=None,
                generation_repair_round=0,
                repair_round=0,
                feedback=None,
                validation_error=None,
            )
            continue
        except SiteValidationError as error:
            batch_error(progress, context, error, response)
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
            generation_next_page=end,
            generation_feedback=None,
            generation_repair_round=0,
            repair_round=0,
            feedback=None,
            validation_error=None,
            generated_at=datetime.now(UTC).isoformat(),
            **limits,
        )
