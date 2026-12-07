from app.runner_commands import RunnerCommandError
from app.website_repository import website_repository


def delete_generation_source(build, customer, remaining):
    if not build.commit_sha or any(other.commit_sha == build.commit_sha for other in remaining):
        return
    from app.website_build import runner_options

    directory = "all_websites/" + customer.slug
    with website_repository(customer.slug, **runner_options()) as repository:
        for _ in range(3):
            repository.git("fetch", "--quiet", "origin", "main")
            repository.git("reset", "--hard", "origin/main")
            current = repository.git("ls-tree", "HEAD", "--", directory)
            if not current:
                return
            original = repository.git("ls-tree", build.commit_sha, "--", directory)
            if current != original:
                return
            repository.git("rm", "-r", "--", directory)
            retained = sorted((other for other in remaining if other.commit_sha), key=lambda other: other.id, reverse=True)
            if retained and repository.git("ls-tree", retained[0].commit_sha, "--", directory):
                repository.git("checkout", retained[0].commit_sha, "--", directory)
            repository.check_scope()
            repository.git("commit", "--quiet", "-m", f"Remove generation {build.id} for {customer.slug}")
            try:
                repository.git("push", "--quiet", "origin", "HEAD:refs/heads/main")
                return
            except RunnerCommandError:
                continue
    raise RunnerCommandError("Zugeordneter Website-Code konnte nicht entfernt werden")
