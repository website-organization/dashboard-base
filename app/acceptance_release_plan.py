from app.acceptance_plan import prepare_acceptance_plan
from app.acceptance_report import correction_feedback
from app.acceptance_static import run_static_check
from app.agent_workspace import agent_workspace
from app.job_action_required import JobActionRequired
from app.source_function_components import shared_function_components
from app.source_function_plan import prepare_source_function_plans
from app.website_pipeline_state import pipeline_phase
from app.website_validation import SiteValidationError


def prepare_release_plan(progress, repository):
    pipeline_phase(progress, 3)
    with agent_workspace(repository.slug, repository.site) as workspace:

        def test_plan():
            progress.save("FUNCTIONS_PLANNING")
            artifact = {**repository.validated_release, "root": repository.root / "dist" / repository.slug}
            prepare_source_function_plans(progress, workspace, shared_function_components(repository.root), artifact)
            plan = prepare_acceptance_plan(progress, workspace)
            if not plan["complete"]:
                issues = [{"path": entry["path"], "code": "test-plan-incomplete"} for entry in plan["originals"]]
                raise SiteValidationError({"step": "test_plan", "issues": issues})
            return {"test_plan": "PASSED"}

        result = run_static_check(progress, workspace, repository, "test_plan", test_plan)
    if result is None:
        entry = progress.state["acceptance"]["checks"]["test_plan"]
        reason = entry.get("blocked_reason")
        if not reason:
            raise SiteValidationError(correction_feedback(progress.state))
        pipeline = {**progress.state["pipeline"], "status": "BLOCKED", "blocked_reason": reason}
        progress.save("ACCEPTANCE_BLOCKED", pipeline=pipeline)
        raise JobActionRequired(reason)
    progress.save("ACCEPTANCE", checks={**progress.state.get("checks", {}), **result})
    pipeline_phase(progress, 4)
