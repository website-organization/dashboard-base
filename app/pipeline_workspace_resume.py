from app.media_cache import restore_cached_media
from app.pipeline_round_actions import run_round_action


def restore_pipeline_workspace(progress, workspace, repository):
    phase = progress.state["pipeline"]["phase"]
    if "response" in progress.state:
        run_round_action(progress, phase, "restore_response", lambda: workspace.apply(progress.state["response"]))
        run_round_action(progress, phase, "restore_media", lambda: restore_cached_media(progress, workspace))
    if phase > 1:
        run_round_action(progress, phase, "restore_repository_tools", repository.prepare)
    if phase > 2:
        run_round_action(progress, phase, "restore_repository", lambda: repository.receive(workspace))
