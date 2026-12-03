from copy import deepcopy
from datetime import UTC, datetime

from app.build_artifact_layout import build_artifact_directory
from app.pipeline_round_actions import finish_pipeline_phase
from app.runner_commands import command_environment
from app.website_correction_planning import prepare_iteration_corrections
from app.website_correction_schema import inspection_areas
from app.website_iteration_context import iteration_instructions, iteration_phase_results, record_iteration_result
from app.website_iteration_inspection import inspect_iteration
from app.website_phase_git import after_phase_commit, before_phase_commit, initialize_phase_git
from app.website_phase_retry_files import clean_phase_retry_files
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from app.website_project_browser import inspect_project_browser
from app.website_project_cleanup import clean_website_project
from app.website_project_phase_execution import execute_project_phase
from app.website_project_preview import ensure_project_preview
from app.website_project_repository import WebsiteProjectRepository
from app.website_project_template import initialize_website_project
from app.website_project_workspace import WebsiteProjectWorkspace


def begin_project_workflow(progress):
    if not progress.state.get("independent_website"):
        progress.save("PENDING", independent_website=True, pipeline=initial_pipeline(4), phase_results={}, active_phase_data=None)
    initialize_phase_git(progress)
    pipeline = progress.state["pipeline"]
    if not pipeline["rounds"] or pipeline["rounds"][-1]["number"] != pipeline["round"]:
        pipeline_phase(progress, 0)
    directory = build_artifact_directory(progress.build_id)
    workspace = WebsiteProjectWorkspace(directory, progress.brief["slug"])
    if not progress.state.get("project_initialized") or not (workspace.site / "package.json").is_file():
        initialize_website_project(workspace.site)
        progress.save(progress.state["stage"], project_initialized=True)
    home = directory / ".runner-home"
    home.mkdir(mode=0o700, exist_ok=True)
    repository = WebsiteProjectRepository(workspace, command_environment(home))
    repository.prepare()
    preview = ensure_project_preview(progress, repository)
    progress.save(progress.state["stage"], working_preview=preview)
    return workspace, repository


def finish_project_round(progress, corrections):
    pipeline = deepcopy(progress.state["pipeline"])
    pipeline["rounds"][-1]["finished_at"] = datetime.now(UTC).isoformat()
    if not corrections["required"]:
        pipeline["status"] = "PASSED"
        checks = {**progress.state.get("checks", {}), "technical_cleanup": "PASSED", "iteration_inspection": "PASSED"}
        progress.save("WEBSITE_READY", pipeline=pipeline, workflow_complete=True, checks=checks)
        return True
    pipeline.update(round=pipeline["round"] + 1, phase=0, status="RUNNING", blocked_reason=None)
    progress.save(
        "REPAIR_PENDING",
        pipeline=pipeline,
        round_instructions=deepcopy(corrections),
        round_findings=[],
        active_phase_data=None,
        workflow_complete=False,
    )
    return False


def run_project_workflow(progress):
    clean_phase_retry_files(progress)
    workspace, repository = begin_project_workflow(progress)
    if progress.state.get("workflow_complete"):
        return workspace, repository
    while True:
        number = progress.state["pipeline"]["round"]
        for phase in (0, 5, 6, 2):
            before_phase_commit(progress, phase)
            execute_project_phase(progress, workspace, repository, phase)
            after_phase_commit(progress, phase)
        completed = iteration_phase_results(progress.state)
        workspace.select_phase(number, 7)
        if "7" not in completed:
            before_phase_commit(progress, 7)
            pipeline_phase(progress, 7)
            cleanup = clean_website_project(progress, repository, workspace)
            record_iteration_result(progress, 7, {"data": cleanup, "findings": [], "instructions": iteration_instructions(progress.state, 7)})
        after_phase_commit(progress, 7)
        workspace.select_phase(number, 4)
        areas = iteration_phase_results(progress.state).get("4", {}).get("areas", {})
        if set(areas) != set(inspection_areas):
            before_phase_commit(progress, 4)
            inspect_iteration(progress, workspace, inspect_project_browser)
        elif not progress.state["pipeline"]["rounds"][-1]["phases"]["4"].get("finished_at"):
            finish_pipeline_phase(progress, 4)
        after_phase_commit(progress, 4)
        workspace.select_phase(number, 8)
        before_phase_commit(progress, 8)
        corrections = prepare_iteration_corrections(progress)
        after_phase_commit(progress, 8)
        if finish_project_round(progress, corrections):
            return workspace, repository
