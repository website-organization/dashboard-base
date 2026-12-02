from app.acceptance_report import digest
from app.agent_workspace import agent_workspace
from app.job_deferred import JobDeferred
from app.technical_cleanup_release import cleanup_release_matches, require_technical_release, technical_tooling


def technical_plan_matches(progress, workspace):
    identity = progress.state.get("acceptance", {}).get("plan", {}).get("identity", {})
    release = progress.state.get("technical_cleanup", {}).get("release")
    return bool(release and identity.get("website") == workspace.fingerprint() and identity.get("technical_cleanup") == digest(release))


def require_repository_cleanup(progress, repository):
    if progress.state.get("recovery") or not progress.state.get("pipeline", {}).get("technical_cleanup_policy"):
        return
    try:
        with agent_workspace(repository.slug, repository.site) as workspace:
            require_technical_release(progress, repository, workspace)
            if not technical_plan_matches(progress, workspace):
                raise JobDeferred("TECHNICAL_CLEANUP_PENDING", 1)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise JobDeferred("TECHNICAL_CLEANUP_PENDING", 30) from error


def repository_cleanup_pending(progress, repository):
    if not progress.state.get("pipeline", {}).get("technical_cleanup_policy"):
        return False
    try:
        with agent_workspace(repository.slug, repository.site) as workspace:
            return not cleanup_release_matches(progress.state, workspace.fingerprint(), technical_tooling(repository)) or not technical_plan_matches(
                progress, workspace
            )
    except (OSError, ValueError, KeyError, TypeError):
        return True
