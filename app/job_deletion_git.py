from contextlib import contextmanager

from app.admin_change_identity import lead_directory
from app.build_artifact_layout import build_artifact_directory
from app.lead_git_repository import LeadGitRepository


def deletion_journal(repository, build_id):
    return repository.root / ".git" / f"delete-{build_id}.json"


@contextmanager
def generation_deletion_git(build, deleting=()):
    lead = lead_directory(build_artifact_directory(build.id, create=False))
    if not (lead / ".git").exists():
        yield None, None
        return
    with LeadGitRepository(lead).locked() as repository:
        yield repository, None


def remove_generation_references(repository, build_id):
    if repository is not None:
        prefix = f"refs/website-builds/{build_id}/"
        for reference in repository.command("for-each-ref", "--format=%(refname)", prefix).splitlines():
            repository.command("update-ref", "-d", reference)


def finish_generation_deletion(repository, build_id):
    if repository is not None:
        deletion_journal(repository, build_id).unlink(missing_ok=True)
