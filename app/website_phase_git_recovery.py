from app.admin_change_identity import lead_directory
from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import build_artifact_directory


def restore_journal_path(build_id):
    return lead_directory(build_artifact_directory(build_id, create=False)) / ".git" / f"restore-{build_id}.json"


def begin_git_restore(progress, commit):
    path = restore_journal_path(progress.build_id)
    write_artifact_file(path, json_artifact({"build_id": progress.build_id, "commit": commit, "state": progress.state}))


def pending_git_restore(build_id):
    import json

    path = restore_journal_path(build_id)
    if not path.exists():
        return None
    entry = json.loads(read_artifact_file(path, maximum=path.stat().st_size))
    state = entry.get("state", {})
    if entry.get("build_id") != build_id or state.get("phase_retry_cleanup", {}).get("git_commit") != entry.get("commit"):
        raise ValueError("Unterbrochene Git-Rücksetzung gehört nicht zum aktuellen Website-Auftrag")
    return state


def finish_git_restore(build_id):
    restore_journal_path(build_id).unlink(missing_ok=True)
