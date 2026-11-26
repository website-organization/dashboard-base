import re
from contextlib import nullcontext

from app.agent_files import AgentFileError
from app.runner_commands import RunnerCommandError


class WebsiteRepositoryConflict(RuntimeError):
    pass


def published_build(repository, marker):
    if not re.fullmatch(r"Website-Build: [1-9][0-9]*/[0-9a-f]{32}", marker):
        raise ValueError("Eindeutige Build-Markierung erforderlich")
    found = repository.git("log", "origin/main", "--format=%H", "--max-count=2", f"--grep=^{marker}$").splitlines()
    if len(found) > 1:
        raise WebsiteRepositoryConflict("Mehrere Commits für denselben Build gefunden")
    if not found:
        return None
    commit = found[0]
    paths = repository.git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", commit).splitlines()
    if not paths or any(not name.startswith(f"all_websites/{repository.slug}/") for name in paths):
        raise AgentFileError("Build-Commit verletzt den zugeordneten Website-Bereich")
    return commit


def publish_build(repository, marker, before_push, save_commit, validate_commit, push_guard=nullcontext, candidate_commit=None):
    repository.check_scope()
    existing = published_build(repository, marker)
    if existing:
        return existing
    if candidate_commit:
        if repository.git("rev-parse", "HEAD") != candidate_commit or marker not in repository.git("log", "-1", "--format=%B").splitlines():
            raise AgentFileError("Vorbereiteter Website-Commit gehört nicht zum aktuellen Auftrag")
        base = repository.git("rev-parse", "HEAD^")
    else:
        repository.git("add", "-A", "--", f"all_websites/{repository.slug}")
        paths = repository.git("diff", "--cached", "--name-only", "-z").split("\0")
        if not any(paths):
            raise WebsiteRepositoryConflict("Website-Build enthält keine neuen Änderungen")
        if any(name and not name.startswith(f"all_websites/{repository.slug}/") for name in paths):
            raise AgentFileError("Commit enthält Änderungen anderer Websites")
        base = repository.git("rev-parse", "HEAD")
        repository.git("commit", "--quiet", "-m", f"Build website {repository.slug}\n\n{marker}")
    for _ in range(3):
        before_push()
        repository.git("fetch", "--quiet", "origin", "main")
        existing = published_build(repository, marker)
        if existing:
            return existing
        remote = repository.git("rev-parse", "origin/main")
        if remote != base:
            if repository.git("merge-base", base, remote) != base:
                raise WebsiteRepositoryConflict("Repository-Hauptbranch wurde während des Builds zurückgesetzt")
            changed = repository.git("diff", base, remote, "--name-only", "-z").split("\0")
            if any(name.startswith(f"all_websites/{repository.slug}/") for name in changed):
                raise WebsiteRepositoryConflict("Zugeordnete Website wurde zwischenzeitlich geändert")
            repository.git("rebase", "origin/main")
            base = remote
            repository.prepare()
            repository.check_lint(base)
        commit = repository.git("rev-parse", "HEAD")
        validate_commit(commit)
        save_commit(commit)
        before_push()
        try:
            with push_guard():
                repository.git("push", "--quiet", "origin", "HEAD:refs/heads/main")
            return commit
        except RunnerCommandError:
            continue
    repository.git("fetch", "--quiet", "origin", "main")
    recovered = published_build(repository, marker)
    if recovered:
        return recovered
    raise RunnerCommandError("Website-Push nach begrenzten Wiederholungen fehlgeschlagen")
