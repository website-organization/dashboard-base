import json
from contextlib import contextmanager

from flask import abort

from app.admin_change_identity import lead_directory
from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.job_deletion_legacy import cleaned_initial_generation
from app.lead_git_repository import LeadGitRepository


def deletion_journal(repository, build_id):
    return repository.root / ".git" / f"delete-{build_id}.json"


def requires_deletion_checkpoint(build):
    state = build.review or {}
    summary = getattr(build, "review_summary", None) or {}
    pipeline = state.get("pipeline") or summary.get("job_view", {}).get("pipeline", {})
    started = any(phase.get("started_at") for row in pipeline.get("rounds", []) for phase in row.get("phases", {}).values())
    return bool(state.get("lead_git") or build.commit_sha or started or state.get("response") or state.get("stage") not in {None, "PENDING"})


def deletion_checkpoint(repository, build, deleting=()):
    reference = repository.reference(f"refs/website-builds/{build.id}/start")
    journal = deletion_journal(repository, build.id)
    if journal.exists():
        record = json.loads(read_artifact_file(journal))
        if record.get("build_id") != build.id or reference and record.get("commit") != reference:
            abort(409, "Gesicherte Git-Rücksetzung gehört nicht zum zu löschenden Auftrag")
        reference = record.get("commit")
        if not reference:
            abort(409, "Gesicherter Git-Ausgangsstand fehlt")
    if reference:
        repository.validate_commit(reference)
        prefix = f"refs/website-builds/{build.id}/"
        for line in repository.command("for-each-ref", "--format=%(refname) %(objectname)", "refs/website-builds/").splitlines():
            name, commit = line.split(" ", 1)
            if name.split("/")[2] in {str(identifier) for identifier in deleting}:
                continue
            discarded = repository.command("rev-list", "--max-count=1", commit, "^HEAD")
            if not name.startswith(prefix) and not discarded and repository.command("rev-list", "--max-count=1", commit, "^" + reference):
                abort(409, "Ein anderer Auftrag hat spätere Git-Stände; bitte zuerst diesen Auftrag löschen")
    elif requires_deletion_checkpoint(build):
        abort(409, "Der gespeicherte Git-Ausgangsstand dieses Auftrags fehlt")
    return reference


@contextmanager
def generation_deletion_git(build, deleting=()):
    lead = lead_directory(build_artifact_directory(build.id, create=False))
    if not (lead / ".git").exists():
        if requires_deletion_checkpoint(build) and not cleaned_initial_generation(build, lead):
            abort(409, "Das lokale Git-Repository für die Auftragsrücksetzung fehlt")
        yield None, None
        return
    with LeadGitRepository(lead).locked() as repository:
        yield repository, deletion_checkpoint(repository, build, deleting)


def restore_deleted_generation(repository, build_id, commit):
    journal = deletion_journal(repository, build_id)
    write_artifact_file(journal, json_artifact({"build_id": build_id, "commit": commit}))
    repository.restore(commit)


def remove_generation_references(repository, build_id):
    if repository is not None:
        prefix = f"refs/website-builds/{build_id}/"
        for reference in repository.command("for-each-ref", "--format=%(refname)", prefix).splitlines():
            repository.command("update-ref", "-d", reference)


def finish_generation_deletion(repository, build_id):
    if repository is not None:
        deletion_journal(repository, build_id).unlink(missing_ok=True)
