import hashlib
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError
from app.runner_commands import RunnerCommandError, run_command


def candidate_body(record, marker):
    body, commit = record.get("body"), record.get("commit")
    if not isinstance(body, str) or not 0 < len(body.encode()) <= 8192 or "\x00" in body:
        raise AgentFileError("Gespeicherter Website-Commit besitzt keinen gültigen Inhalt")
    encoded = body.encode()
    digest = hashlib.sha1(b"commit " + str(len(encoded)).encode() + b"\x00" + encoded, usedforsecurity=False).hexdigest()
    if commit != digest or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise AgentFileError("Gespeicherter Website-Commit widerspricht seiner Prüfsumme")
    if "\n\n" not in body:
        raise AgentFileError("Gespeicherter Website-Commit besitzt keine vollständigen Metadaten")
    header, message = body.split("\n\n", 1)
    trees = [line[5:] for line in header.splitlines() if line.startswith("tree ")]
    parents = [line[7:] for line in header.splitlines() if line.startswith("parent ")]
    if len(trees) != 1 or len(parents) != 1 or any(not re.fullmatch(r"[a-f0-9]{40}", value) for value in [*trees, *parents]):
        raise AgentFileError("Gespeicherter Website-Commit benötigt seinen eindeutigen ursprünglichen Stand")
    if marker not in message.splitlines() or record.get("marker") != marker:
        raise AgentFileError("Gespeicherter Website-Commit gehört zu einer anderen Erstellungsfreigabe")
    return body, trees[0], parents[0]


def remember_candidate(progress, repository, commit):
    if "pipeline" not in progress.state:
        return
    message = repository.git("log", "-1", "--format=%B", commit)
    if progress.marker not in message.splitlines():
        return
    body = run_command(["git", "cat-file", "commit", commit], repository.root, repository.git_environment)
    record = {"commit": commit, "body": body, "marker": progress.marker}
    candidate_body(record, progress.marker)
    if progress.state.get("candidate_commit") != record:
        progress.save("CANDIDATE_READY", candidate_commit=record)


def restore_candidate(progress, repository):
    record = progress.state.get("candidate_commit")
    if "pipeline" not in progress.state or not record or record.get("marker") != progress.marker:
        return None
    body, tree, parent = candidate_body(record, progress.marker)
    repository.git("cat-file", "-e", parent + "^{commit}")
    if repository.git("merge-base", parent, "origin/main") != parent:
        raise AgentFileError("Gespeicherter Website-Commit besitzt keinen gültigen Hauptbranch-Vorgänger")
    with TemporaryDirectory(prefix="website-candidate-", dir=repository.root / ".git") as directory:
        environment = {**repository.git_environment, "GIT_INDEX_FILE": str(Path(directory) / "index")}
        run_command(["git", "read-tree", parent], repository.root, environment)
        run_command(["git", "add", "-A", "--", f"all_websites/{repository.slug}"], repository.root, environment)
        current = run_command(["git", "write-tree"], repository.root, environment).strip()
        if current != tree:
            return None
        path = Path(directory) / "commit"
        path.write_text(body)
        restored = repository.git("hash-object", "-t", "commit", "-w", str(path))
        if restored != record["commit"]:
            raise AgentFileError("Wiederhergestellter Website-Commit besitzt eine andere Identität")
    changed = repository.git("diff-tree", "--no-commit-id", "--name-only", "-r", parent, restored).splitlines()
    if not changed or any(not name.startswith(f"all_websites/{repository.slug}/") for name in changed):
        raise AgentFileError("Wiederhergestellter Website-Commit verändert fremde Bereiche")
    try:
        repository.git("reset", "--hard", restored)
    except RunnerCommandError as error:
        raise AgentFileError("Gespeicherter Website-Stand konnte nicht wiederhergestellt werden") from error
    return restored
