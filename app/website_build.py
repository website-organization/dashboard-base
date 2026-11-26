from pathlib import Path

from flask import current_app

from app.agent_context import build_context
from app.build_progress import BuildProgress, build_lock
from app.failed_pipeline_round import retry_round_state
from app.job_action_required import JobActionRequired
from app.preview_publish import publish_checked_preview
from app.repository_publish import published_build
from app.update_rebase import restore_published_update
from app.website_build_commit import commit_generated_website
from app.website_generation import generate_website
from app.website_pipeline_state import next_pipeline_round
from app.website_repository import website_repository
from app.website_validation import SiteValidationError
from app.worker import IntegrationUnavailable


def runner_options():
    configuration = current_app.config
    directory = configuration.get("WEBSITE_RUNNER_DIRECTORY")
    if not directory:
        raise IntegrationUnavailable("Website-Runner ist nicht konfiguriert")
    location = Path(directory)
    if location.is_symlink():
        raise IntegrationUnavailable("Website-Runner benötigt einen eigenen privaten Speicher")
    location.mkdir(parents=True, exist_ok=True, mode=0o700)
    location.chmod(0o700)
    return {
        "directory": location,
        "repository": configuration["WEBSITE_REPOSITORY_URL"],
        "ssh_identity": configuration.get("WEBSITE_GIT_KEY_FILE"),
        "known_hosts": configuration.get("WEBSITE_GIT_HOSTS_FILE"),
        "credential_file": configuration.get("WEBSITE_GIT_CREDENTIAL_FILE"),
    }


def create_website(payload):
    build_id, _ = build_context(payload)
    options = runner_options()
    with build_lock(build_id):
        progress = BuildProgress(payload)
        with website_repository(progress.brief["slug"], **options) as repository:
            if progress.state.get("undo"):
                from app.preview_undo_build import restore_demo

                restore_demo(payload, repository)
                return
            commit = published_build(repository, progress.marker)
            while not commit:
                try:
                    if generate_website(progress, repository, options["directory"]) is False:
                        from app.website_updates import unchanged_update

                        unchanged_update(progress)
                        return
                    commit = commit_generated_website(progress, repository)
                except SiteValidationError as error:
                    if progress.state.get("repair_round", 0) >= 2 and "pipeline" not in progress.state:
                        progress.save("VALIDATION_FAILED", validation_error=error.feedback)
                        raise
                    pipeline = next_pipeline_round(progress.state, error.feedback)
                    progress.save(
                        "REPAIR_PENDING", feedback=error.feedback, validation_error=error.feedback, pipeline=pipeline, **retry_round_state()
                    )
                    if pipeline["status"] == "BLOCKED":
                        raise JobActionRequired(pipeline["blocked_reason"]) from error
                    repository.git("reset", "--hard", "origin/main")
                    repository.validated_release = None
            restore_published_update(progress, commit)
            publish_checked_preview(progress, repository, commit)
            progress.complete(commit, repository.git("rev-parse", f"{commit}:all_websites/{progress.brief['slug']}"))
