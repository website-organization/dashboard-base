from copy import deepcopy
from datetime import UTC, datetime

from app.admin_change_cleanup import clean_admin_changes
from app.admin_change_design import design_admin_change
from app.admin_change_inspection import inspect_admin_change
from app.admin_change_media import prepare_admin_media
from app.admin_change_parallel import implement_admin_change
from app.admin_change_plan import plan_admin_change
from app.admin_change_rules import initialize_admin_rules
from app.admin_change_trace import assess_change, save_change
from app.admin_change_workspace import AdminChangeWorkspace
from app.build_artifact_layout import build_artifact_directory
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.pipeline_failure_types import external_failure
from app.pipeline_round_actions import finish_pipeline_phase, record_round_action, record_round_finding
from app.runner_commands import command_environment
from app.website_iteration_context import record_iteration_result
from app.website_phase_git import after_phase_commit, before_phase_commit, initialize_phase_git
from app.website_phase_retry_files import clean_phase_retry_files
from app.website_pipeline_phases import phase_order
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from app.website_project_preview import ensure_project_preview
from app.website_project_repository import WebsiteProjectRepository
from app.website_project_template import refresh_project_tools


def admin_workflow_error(review):
    pipeline = review.get("pipeline", {})
    if pipeline.get("status") not in {"PASSED", "COMPLETED"} or not review.get("admin_change_ready"):
        return "Der Admin-Änderungsauftrag ist noch nicht vollständig geprüft."
    phases = pipeline.get("rounds", [{}])[-1].get("phases", {})
    if any(phases.get(str(phase), {}).get("status") != "PASSED" for phase in phase_order(pipeline) if phase != 4):
        return "Die vorbereitenden Phasen, Umsetzung oder technische Prüfung des Änderungsauftrags sind nicht abgeschlossen."
    if phases.get("4", {}).get("status") != "COMPLETED":
        return "Die Änderungsprüfung konnte nicht vollständig ausgeführt werden."
    return None


def run_admin_change(progress):
    clean_phase_retry_files(progress)
    directory = build_artifact_directory(progress.build_id)
    workspace = AdminChangeWorkspace(directory, progress.brief["slug"])
    if not (workspace.site / "package.json").is_file():
        raise JobActionRequired("Für den Adminauftrag fehlt der aktuelle generierte Website-Code")
    if not progress.state.get("independent_website"):
        progress.save("PENDING", independent_website=True, pipeline=initial_pipeline(8), phase_results={}, admin_change={})
    policy = progress.state["pipeline"]["policy"]
    initialize_admin_rules(directory, progress.brief["requested_changes"], policy)
    initialize_phase_git(progress)
    if not progress.state["pipeline"]["rounds"]:
        pipeline_phase(progress, phase_order(progress.state["pipeline"])[0])
    home = directory / ".runner-home"
    home.mkdir(mode=0o700, exist_ok=True)
    repository = WebsiteProjectRepository(workspace, command_environment(home))
    refresh_project_tools(workspace.site)
    repository.prepare()
    preview = ensure_project_preview(progress, repository)
    progress.save(progress.state["stage"], working_preview=preview)
    if progress.state.get("run_finished"):
        if admin_workflow_error(progress.state):
            raise JobActionRequired(admin_workflow_error(progress.state))
        return workspace, repository
    for phase in phase_order(progress.state["pipeline"]):
        if str(phase) in progress.state.get("phase_results", {}).get("1", {}):
            after_phase_commit(progress, phase)
            continue
        before_phase_commit(progress, phase)
        pipeline_phase(progress, phase)
        workspace.select_phase(1, phase)
        record_round_action(progress, phase, "admin_change", "RUNNING")
        try:
            plan = progress.state.get("admin_change", {}).get("plan")
            if phase == 5:
                result = design_admin_change(progress, workspace, assess_change)
            elif phase == 0:
                result = plan_admin_change(progress, workspace, assess_change)
                save_change(progress, plan=result)
            elif phase == 9:
                result = prepare_admin_media(progress, workspace, plan)
            elif phase == 2:
                result = implement_admin_change(progress, workspace, plan)
            elif phase == 7:
                result = clean_admin_changes(progress, workspace, repository)
            else:
                result = inspect_admin_change(progress, workspace, assess_change)
        except JobDeferred:
            raise
        except Exception as error:
            record_round_finding(progress, phase, "admin_change", error)
            record_round_action(progress, phase, "admin_change", "FAILED", reason=str(error))
            finish_pipeline_phase(progress, phase)
            if external_failure(error):
                raise
            pipeline = deepcopy(progress.state["pipeline"])
            pipeline["status"] = "FAILED"
            pipeline["rounds"][-1]["finished_at"] = datetime.now(UTC).isoformat()
            progress.save("VALIDATION_FAILED", pipeline=pipeline, run_finished=True, admin_change_ready=False)
            after_phase_commit(progress, phase)
            raise JobActionRequired(str(error)) from error
        record_round_action(progress, phase, "admin_change", "COMPLETED")
        findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] != phase or entry["action"] != "admin_change"]
        if findings != progress.state.get("round_findings", []):
            progress.save("ADMIN_CHANGE", round_findings=findings)
        record_iteration_result(progress, phase, {"data": result, "findings": result.get("findings", []) if phase == 4 else []})
        finish_pipeline_phase(progress, phase)
        after_phase_commit(progress, phase)
    inspection = progress.state["admin_change"]["inspection"]
    complete = inspection["execution_status"] == "COMPLETED"
    passed = complete and not inspection["findings"]
    pipeline = deepcopy(progress.state["pipeline"])
    pipeline.update(status="PASSED" if passed else "COMPLETED" if complete else "FAILED")
    pipeline["rounds"][-1]["finished_at"] = datetime.now(UTC).isoformat()
    progress.save(
        "WEBSITE_READY",
        pipeline=pipeline,
        run_finished=True,
        admin_change_ready=complete,
        workflow_complete=passed,
        checks={"iteration_inspection": "PASSED" if passed else "FAILED"},
    )
    if not complete:
        raise JobActionRequired("Die Änderungsprüfung konnte nicht vollständig ausgeführt werden")
    return workspace, repository
