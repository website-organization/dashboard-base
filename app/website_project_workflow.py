from app.build_artifact_layout import build_artifact_directory
from app.job_completed import JobCompletedWithFindings
from app.pipeline_round_actions import finish_pipeline_phase
from app.runner_commands import command_environment
from app.website_correction_schema import inspection_areas
from app.website_iteration_context import iteration_instructions, iteration_phase_results, record_iteration_result
from app.website_iteration_inspection import inspect_iteration
from app.website_phase_git import after_phase_commit, before_phase_commit, initialize_phase_git
from app.website_phase_retry_files import clean_phase_retry_files
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from app.website_project_agents import initialize_project_agents
from app.website_project_browser import inspect_project_browser
from app.website_project_cleanup import clean_website_project
from app.website_project_phase_execution import execute_project_phase
from app.website_project_preview import ensure_project_preview
from app.website_project_repository import WebsiteProjectRepository
from app.website_project_template import initialize_website_project
from app.website_project_workspace import WebsiteProjectWorkspace
from app.website_single_run import WebsiteInspectionFailed, finish_project_run, single_run_pipeline


def begin_project_workflow(progress):
    if not progress.state.get("independent_website"):
        progress.save("PENDING", independent_website=True, pipeline=initial_pipeline(6), phase_results={}, active_phase_data=None)
    single_run_pipeline(progress)
    initialize_project_agents(progress.build_id, refresh=True)
    initialize_phase_git(progress)
    pipeline = progress.state["pipeline"]
    if not pipeline["rounds"] or pipeline["rounds"][-1]["number"] != pipeline["round"]:
        pipeline_phase(progress, 0)
    directory = build_artifact_directory(progress.build_id)
    workspace = WebsiteProjectWorkspace(directory, progress.brief["slug"])
    if progress.state.get("project_framework") != "react-spa-v4" or not (workspace.site / "package.json").is_file():
        package = workspace.site / "package.json"
        previous_package = package.read_bytes() if package.is_file() and not package.is_symlink() else None
        initialize_website_project(workspace.site, update=True)
        if package.read_bytes() != previous_package:
            for path in (workspace.site / "package-lock.json", workspace.site / "node_modules/.package-lock.json"):
                path.unlink(missing_ok=True)
        progress.save(progress.state["stage"], project_initialized=True, project_framework="react-spa-v4")
    home = directory / ".runner-home"
    home.mkdir(mode=0o700, exist_ok=True)
    repository = WebsiteProjectRepository(workspace, command_environment(home))
    repository.prepare()
    preview = ensure_project_preview(progress, repository)
    progress.save(progress.state["stage"], working_preview=preview)
    return workspace, repository


def run_project_workflow(progress):
    if progress.brief.get("admin_change_job_id"):
        from app.admin_change_workflow import run_admin_change

        return run_admin_change(progress)
    clean_phase_retry_files(progress)
    workspace, repository = begin_project_workflow(progress)
    if progress.state.get("workflow_complete"):
        return workspace, repository
    if progress.state.get("run_finished"):
        if progress.state["pipeline"].get("status") == "COMPLETED":
            return workspace, repository
        raise WebsiteInspectionFailed("Der Durchlauf ist beendet. Fehler über Erneut versuchen in der betreffenden Phase beheben.")
    number = progress.state["pipeline"]["round"]
    for phase in (0, 5, 6, 9, 2):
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
    try:
        from app.website_generation_recovery import reconcile_generation_errors

        reconcile_generation_errors(progress, progress.state.get("project_generation", {}))
        finish_project_run(progress)
    except JobCompletedWithFindings:
        return workspace, repository
    return workspace, repository
