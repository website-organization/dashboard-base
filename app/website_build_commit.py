from app.acceptance_release import check_release
from app.agent_workspace import agent_workspace
from app.build_fencing import build_publication_guard
from app.failed_pipeline_round import review_failed_round
from app.pipeline_round_actions import record_round_finding, round_failures
from app.preview_release import prepare_checked_release
from app.repository_publish import publish_build
from app.website_candidate import remember_candidate, restore_candidate
from app.website_validation import SiteValidationError


def commit_generated_website(progress, repository):
    def validate(commit):
        remember_candidate(progress, repository, commit)
        try:
            return check_release(progress, repository, commit, lambda: prepare_checked_release(progress, repository, commit))
        except round_failures as error:
            if "pipeline" not in progress.state:
                raise
            with agent_workspace(repository.slug, repository.site) as workspace:
                feedback = record_round_finding(progress, 4, "release", error)
                feedback = review_failed_round(progress, workspace, repository, feedback)
            raise SiteValidationError(feedback) from error

    def remember(commit):
        progress.save("COMMITTED", commit_sha=commit)

    candidate = restore_candidate(progress, repository)
    if (
        candidate is None
        and "pipeline" in progress.state
        and not repository.git("status", "--porcelain", "--ignored", "--", f"all_websites/{repository.slug}")
    ):
        commit = repository.git("rev-parse", "HEAD")
        validate(commit)
        remember(commit)
        return commit
    return publish_build(
        repository,
        progress.marker,
        progress.verify,
        remember,
        validate,
        lambda: build_publication_guard(progress),
        candidate_commit=candidate,
    )
