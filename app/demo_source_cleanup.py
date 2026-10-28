from app.demo_retirement import retirement_guard
from app.runner_commands import RunnerCommandError
from app.website_build import runner_options
from app.website_repository import website_repository


def delete_expired_source(payload):
    slug, operation = payload["publication"]["slug"], payload["operation"]
    directory = "all_websites/" + slug
    with website_repository(slug, **runner_options()) as repository:
        for _ in range(3):
            repository.git("fetch", "--quiet", "origin", "main")
            repository.git("reset", "--hard", "origin/main")
            if not repository.git("ls-tree", "HEAD", "--", directory):
                found = repository.git(
                    "log", "origin/main", "--format=%H", "--max-count=2", f"--grep=^Demo-Retirement: {operation}$", "--", directory
                )
                commits = found.splitlines()
                if len(commits) > 1:
                    raise ValueError("Mehrere Lösch-Commits für denselben Bereinigungsauftrag")
                with retirement_guard(payload, source=True):
                    return commits[0] if commits else None
            if repository.site.is_symlink() or (repository.root / "all_websites").is_symlink():
                raise ValueError("Demo-Quellordner darf keine Verknüpfung sein")
            repository.git("rm", "-r", "--", directory)
            repository.check_scope()
            paths = repository.git("diff", "--cached", "--name-only", "-z").split("\0")
            if not any(paths) or any(name and not name.startswith(directory + "/") for name in paths):
                raise ValueError("Quellbereinigung würde fremde Website-Dateien verändern")
            repository.git("commit", "--quiet", "-m", f"Remove expired demo {slug}\n\nDemo-Retirement: {operation}")
            commit = repository.git("rev-parse", "HEAD")
            try:
                with retirement_guard(payload, source=True):
                    repository.git("push", "--quiet", "origin", "HEAD:refs/heads/main")
                return commit
            except RunnerCommandError:
                continue
    raise RunnerCommandError("Quellbereinigung nach begrenzten Push-Wiederholungen fehlgeschlagen")
