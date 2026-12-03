import json

from flask import current_app

from app.agent_cli import generate_changes
from app.pipeline_failure_types import external_failure, round_failures
from app.pipeline_round_actions import record_round_action, record_round_finding, run_round_action
from app.rebuild_form_materials import planning_form_materials
from app.source_downloads import prepare_source_downloads
from app.source_media_preparation import prepare_source_media
from app.source_panorama_media import prepare_panorama_media
from app.source_routes import page_routes
from app.website_planning_state import require_stage
from app.website_project_materials import prepare_project_materials, provide_project_texts
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


def implement_project(progress, workspace):
    source = prepare_project_materials(progress)
    for name, action in (
        ("source_media", lambda: prepare_source_media(progress, workspace)),
        ("source_downloads", lambda: prepare_source_downloads(progress, workspace)),
        ("panorama_media", lambda: prepare_panorama_media(progress, workspace)),
    ):
        run_round_action(progress, 2, name, action)
    pages = progress.state["website_planning"]["DESIGN"]["data"]["pages"]
    number = progress.state["pipeline"]["round"]
    saved = progress.state.get("project_generation", {})
    completed = set(saved.get("completed", [])) if saved.get("round") == number else set()
    for start, page in enumerate(pages):
        selected = [page]
        if all(page["id"] in completed for page in selected):
            continue
        running = {"round": number, "completed": sorted(completed), "current_pages": [page["id"] for page in selected]}
        progress.save("GENERATING", project_generation=running)
        record_round_action(progress, 2, "generation", "RUNNING")
        try:
            implement_project_batch(progress, workspace, source, selected, start, len(pages))
        except round_failures as error:
            if external_failure(error):
                raise
            feedback = {
                "step": "implementation",
                "issues": [
                    {"path": page["path"], "page_id": page["id"], "code": "implementation-failed", "message": str(error)} for page in selected
                ],
                "cause": error.feedback
                if isinstance(error, SiteValidationError)
                else {"path": getattr(error, "path", "Website"), "error": str(error)},
            }
            record_round_finding(progress, 2, "generation", SiteValidationError(feedback))
            record_round_action(progress, 2, "generation", "FAILED")
        else:
            record_round_action(progress, 2, "generation", "COMPLETED")
            completed.update(page["id"] for page in selected)
        progress.save(
            "IMPLEMENTED",
            response=saved_response(workspace, progress.state.get("base_names", [])),
            project_generation={"round": number, "completed": sorted(completed), "current_pages": []},
        )
    return {"files": workspace.snapshot(), "source_downloads": progress.state.get("source_downloads", [])}


def implement_project_batch(progress, workspace, source, selected, start, total):
    paths = {page["path"] for page in selected}
    first = progress.state["pipeline"]["round"] == 1
    brief = {
        "independent_website": True,
        "context": {key: progress.context[key] for key in ("round", "phase", "instructions")},
        "design": require_stage(progress, "DESIGN"),
        "mapping": require_stage(progress, "MAPPING"),
        "target_pages": selected,
        "original_website": {**source, "pages": [{**page, "source_page_index": index} for index, page in enumerate(source["pages"])]},
        "page_routes": page_routes(source),
        "media_plan": progress.state.get("media_plan", []),
        "media_library": progress.state.get("media_library", []),
        "source_downloads": progress.state.get("source_downloads", []),
        "form_materials": planning_form_materials(progress.state),
        "project_packages": json.loads((workspace.site / "package.json").read_text())["dependencies"],
        "task": "Setze ausschließlich die aktuellen Anweisungen und verbindlichen Phasenergebnisse für target_pages um. "
        "Erhalte andere HTML-Seiten und alle nicht betroffenen Inhalte. Eigene gemeinsame CSS-/TypeScript-Dateien dürfen angepasst werden. "
        "Nutze die bereitgestellten Originaltextkonstanten nach Quellseitenindex und Textposition. Beachte sämtliche Mappingentscheidungen. "
        "Design und Mapping sind die vollständige verbindliche Umsetzungsgrundlage. "
        "Alle Medien stehen bereits im eigenen Projekt bereit; media bleibt leer. Außerhalb betroffener Stellen nichts ändern.",
    }
    if first:
        brief["generation_batch"] = {"start": start, "end": start + len(selected), "total": total, "paths": [page["path"] for page in selected]}
    configuration = current_app.config
    response = generate_changes(
        workspace,
        brief,
        binary=configuration["CODEX_BINARY"],
        authentication_directory=configuration.get("CODEX_HOME"),
        timeout=configuration["CODEX_TIMEOUT"],
    )
    if response.get("media"):
        raise ValueError("Die Umsetzung muss die Medien aus der aktuellen Erfassung verwenden")
    if any(entry["path"].endswith(".html") and entry["path"] not in paths for entry in response["files"]):
        raise ValueError("Umsetzung verändert eine HTML-Seite außerhalb ihrer aktuellen Zielseiten")
    planned = {page["path"] for page in progress.state["website_planning"]["DESIGN"]["data"]["pages"]}
    if planned.intersection(response["delete"]):
        raise ValueError("Umsetzung darf keine im aktuellen Design vorgesehenen Seiten entfernen")
    provide_project_texts(workspace, source, response)
    workspace.apply({"files": response["files"], "delete": response["delete"]})
