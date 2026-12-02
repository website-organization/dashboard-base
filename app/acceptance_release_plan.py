from app.acceptance_plan import prepare_acceptance_plan
from app.acceptance_report import acceptance_report, digest, finish_check
from app.acceptance_static_plan import prepare_static_acceptance_plan
from app.acceptance_tools import acceptance_tools
from app.agent_workspace import agent_workspace
from app.function_contracts import prepare_function_contracts
from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.source_function_components import shared_function_components
from app.source_function_plan import prepare_source_function_plans
from app.technical_cleanup import ensure_technical_cleanup
from app.technical_cleanup_release import require_technical_release
from app.website_pipeline_state import pipeline_phase
from app.working_preview_publish import publish_working_preview


def prepare_workspace_plan(progress, repository, workspace):
    ensure_technical_cleanup(progress, repository, workspace)
    require_technical_release(progress, repository, workspace)
    pipeline_phase(progress, 3)
    preview_identity = digest(progress.state["technical_cleanup"]["release"])
    if progress.state.get("technical_working_preview_identity") != preview_identity:
        publish_working_preview(progress, repository)
        progress.save(progress.state["stage"], technical_working_preview_identity=preview_identity)
    require_technical_release(progress, repository, workspace)
    if progress.state.get("source", {}).get("pages"):
        run_round_action(
            progress,
            3,
            "function_planning",
            lambda: prepare_source_function_plans(progress, workspace, shared_function_components(repository.root)),
        )
    run_round_action(progress, 3, "function_contracts", lambda: prepare_function_contracts(progress, workspace))
    plan = run_round_action(progress, 3, "acceptance_plan", lambda: prepare_acceptance_plan(progress, workspace))
    if plan is None:
        plan = prepare_static_acceptance_plan(progress, workspace)
    plan["identity"]["tooling"] = run_round_action(progress, 3, "plan_tooling", lambda: acceptance_tools(repository))
    progress.save("ACCEPTANCE_PLANNED", acceptance={**acceptance_report(progress.state), "plan": plan})
    evidence = {"plan_created": True, "complete": plan["complete"], "blocked_pages": plan.get("blocked_pages", {})}
    issues = [issue for entry in progress.state.get("round_findings", []) if entry["phase"] == 3 for issue in entry["feedback"].get("issues", [])]
    if not plan["complete"] and not issues:
        issues = [{"path": "Website", "code": "test-plan-incomplete", "message": "Ausführbare Prüffälle fehlen im gespeicherten Plan"}]
    report = finish_check(
        acceptance_report(progress.state),
        "test_plan",
        "FAILED" if issues else "PASSED",
        evidence,
        {"step": "test_plan", "issues": issues} if issues else None,
    )
    progress.save("ACCEPTANCE_PLANNED", acceptance=report)
    finish_pipeline_phase(progress, 3)
    pipeline_phase(progress, 4)
    return plan


def prepare_release_plan(progress, repository, workspace=None):
    if workspace is not None:
        return prepare_workspace_plan(progress, repository, workspace)
    with agent_workspace(repository.slug, repository.site) as workspace:
        return prepare_workspace_plan(progress, repository, workspace)
