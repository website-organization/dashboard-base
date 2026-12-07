from pathlib import Path

from flask import current_app

from app.agent_context import build_context
from app.agent_files import AgentFileError
from app.build_progress import BuildProgress, build_lock
from app.pipeline_retry_state import retry_round_state
from app.pipeline_round_actions import record_round_finding, round_failures
from app.pipeline_round_completion import completed_round_feedback, finish_unavailable_checks
from app.pipeline_round_recovery import finish_executable_round
from app.preview_publish import publish_checked_preview
from app.repository_publish import published_build
from app.technical_cleanup_gate import repository_cleanup_pending
from app.update_rebase import restore_published_update
from app.website_build_commit import commit_generated_website
from app.website_generation import generate_website
from app.website_pipeline_phases import phase_position
from app.website_pipeline_state import next_pipeline_round
from app.website_repository import website_repository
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
        independent = progress.state.get("independent_website") or not progress.state.get("pipeline") and progress.state.get("stage") == "PENDING"
        if independent and not progress.brief.get("update_request_id") and not progress.state.get("undo"):
            from app.website_project_publication import publish_website_project

            try:
                publish_website_project(progress, options)
            except AgentFileError as error:
                current_app.logger.exception("Website-Auftrag %s: %s: %s", progress.build_id, error.path, str(error)[:4000])
                raise
            return
        with website_repository(progress.brief["slug"], **options) as repository:
            if progress.state.get("undo"):
                from app.preview_undo_build import restore_demo

                restore_demo(payload, repository)
                return
            commit = published_build(repository, progress.marker)
            while True:
                try:
                    if commit and repository_cleanup_pending(progress, repository):
                        progress.save("TECHNICAL_CLEANUP_PENDING", commit_sha=None, candidate_commit=None)
                        commit = None
                    if not commit and generate_website(progress, repository, options["directory"]) is False:
                        from app.website_updates import unchanged_update

                        unchanged_update(progress)
                        return
                    if not commit:
                        commit = commit_generated_website(progress, repository)
                    restore_published_update(progress, commit)
                    publish_checked_preview(progress, repository, commit)
                    break
                except round_failures as error:
                    if "pipeline" not in progress.state:
                        raise
                    phase = progress.state["pipeline"]["phase"]
                    record_round_finding(progress, phase, "build_or_publication", error)
                    try:
                        finish_executable_round(progress, repository, options["directory"])
                    except round_failures as recovery_error:
                        record_round_finding(progress, progress.state["pipeline"]["phase"], "remaining_steps", recovery_error)
                    if phase_position(progress.state["pipeline"], phase) < phase_position(progress.state["pipeline"], 4) and repository.site.is_dir():
                        try:
                            commit = commit_generated_website(progress, repository)
                            restore_published_update(progress, commit)
                            publish_checked_preview(progress, repository, commit)
                            break
                        except round_failures as remaining_error:
                            record_round_finding(progress, 4, "remaining_publication", remaining_error)
                    report = progress.state.get("acceptance", {}).get("checks", {})
                    missing = [name for name, check in report.items() if check["status"] in {"PENDING", "RUNNING"}]
                    finish_unavailable_checks(progress, missing, "Fehlende Ausführungsgrundlage; Befund: " + str(error)[:2000])
                    feedback = completed_round_feedback(progress)
                    pipeline = next_pipeline_round(progress.state, feedback)
                    progress.save("REPAIR_PENDING", feedback=feedback, validation_error=feedback, pipeline=pipeline, **retry_round_state())
                    commit = None
                    repository.git("reset", "--hard", "origin/main")
                    repository.validated_release = None
            progress.complete(commit, repository.git("rev-parse", f"{commit}:all_websites/{progress.brief['slug']}"))
