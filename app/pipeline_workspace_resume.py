from app.media_cache import restore_cached_media
from app.pipeline_round_actions import run_round_action
from app.website_pipeline_phases import phase_position


def restore_pipeline_workspace(progress, workspace, repository):
    phase = progress.state["pipeline"]["phase"]
    position = phase_position(progress.state["pipeline"])
    if "response" in progress.state:
        run_round_action(progress, phase, "restore_response", lambda: workspace.apply(progress.state["response"]))
        run_round_action(progress, phase, "restore_media", lambda: restore_cached_media(progress, workspace))
    if position > phase_position(progress.state["pipeline"], 1):
        run_round_action(progress, phase, "restore_repository_tools", repository.prepare)
    if position > phase_position(progress.state["pipeline"], 2):
        run_round_action(progress, phase, "restore_repository", lambda: repository.receive(workspace))
