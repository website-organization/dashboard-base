import secrets

from app.acceptance_release import check_release
from app.build_fencing import build_publication_guard
from app.build_website_artifacts import store_website_artifact
from app.preview_release import prepare_checked_release
from app.repository_publish import publish_build, published_build
from app.website_candidate import remember_candidate, restore_candidate


def commit_generated_website(progress, repository):
    if progress.state.get("pipeline", {}).get("technical_cleanup_policy"):
        published = published_build(repository, progress.marker)
        if published and repository.git("status", "--porcelain", "--", f"all_websites/{repository.slug}"):
            revisions = progress.state.get("publication_revisions", [])
            progress.save(
                "PUBLICATION_REVISION",
                publication_revisions=[*revisions, {"commit": published, "marker": progress.marker}],
                token=secrets.token_hex(16),
                candidate_commit=None,
                commit_sha=None,
            )

    def validate(commit):
        store_website_artifact(progress, repository, repository.git("rev-parse", f"{commit}:all_websites/{repository.slug}"))
        remember_candidate(progress, repository, commit)
        return check_release(progress, repository, commit, lambda: prepare_checked_release(progress, repository, commit))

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
    commit = publish_build(
        repository,
        progress.marker,
        progress.verify,
        remember,
        validate,
        lambda: build_publication_guard(progress),
        candidate_commit=candidate,
    )
    tree = repository.git("rev-parse", f"{commit}:all_websites/{repository.slug}")
    progress.save("COMMITTED", commit_sha=commit, repository_source_tree=tree, expected_repository_tree=tree)
    return commit
