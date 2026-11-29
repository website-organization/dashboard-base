from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.source_resource_preparation import prepare_source_resources
from app.update_baseline import inherit_update_baseline
from app.update_planning import update_reference_views
from app.update_validation import update_source


def prepare_update_capture(progress, workspace, repository, original, attach):
    source = run_round_action(progress, 0, "update_source", lambda: update_source(workspace, progress.brief["requested_changes"]))
    attachments = run_round_action(progress, 0, "update_attachments", lambda: attach(progress, workspace)) or []
    if source and not progress.state.get("source", {}).get("pages"):
        progress.save(
            "SOURCE_READY",
            source=source,
            base_fingerprint=original,
            base_sha=repository.git("rev-parse", "HEAD"),
            base_names=list(workspace.files()),
            source_function_policy=1,
            source_presentation_policy=1,
        )
    if source:
        run_round_action(progress, 0, "update_baseline", lambda: inherit_update_baseline(progress, repository, workspace, source))
    if progress.state.get("source", {}).get("pages"):
        run_round_action(progress, 0, "update_resources", lambda: prepare_source_resources(progress, workspace.root, update=True))
        run_round_action(progress, 0, "update_references", lambda: update_reference_views(progress, repository))
    finish_pipeline_phase(progress, 0)
    return attachments
