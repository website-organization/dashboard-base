import re

from sqlalchemy import select

from app.database import database
from app.mock_reset_state import reset_guard
from app.models import WebsiteBuild
from app.preview_publish import publisher_environment
from app.runner_commands import RunnerCommandError, run_command
from app.website_build import runner_options
from app.website_publication import published_website
from app.website_repository import website_repository


def own_source_versions(repository, customer_id):
    trees, commits = set(), []
    for build in database.session.scalars(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer_id)):
        recovery = (build.review or {}).get("recovery", {})
        for commit in [build.commit_sha, recovery.get("commit")]:
            if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
                continue
            try:
                if repository.git("merge-base", commit, "origin/main") == commit:
                    trees.add(repository.git("rev-parse", f"{commit}:all_websites/{repository.slug}"))
                    commits.append(commit)
            except RunnerCommandError:
                continue
    return trees, sorted(set(commits))


def remove_mock_source(case_id):
    with reset_guard(case_id) as (case, _, customer):
        slug, customer_id, run_id = case.slug, customer.id, case.run_id
    marker = f"Mock-Reset: {run_id}/{case_id}"
    with website_repository(slug, **runner_options()) as repository:
        for _ in range(3):
            repository.git("fetch", "--quiet", "origin", "main")
            repository.git("reset", "--hard", "origin/main")
            trees, commits = own_source_versions(repository, customer_id)
            directory = "all_websites/" + slug
            if not repository.git("ls-tree", "HEAD", "--", directory):
                found = repository.git("log", "origin/main", "--format=%H", "--max-count=2", f"--grep=^{marker}$", "--", directory).splitlines()
                if len(found) > 1:
                    raise ValueError("Mehrere Quellbereinigungen für denselben Mock-Testlauf")
                return {"commit": found[0] if found else None, "build_commits": commits}
            current_tree = repository.git("rev-parse", "HEAD:" + directory)
            if current_tree not in trees or repository.site.is_symlink():
                raise ValueError("Aktuelle Mock-Quelle gehört nicht zu einem eigenen gepushten Testbuild")
            repository.prepare()
            repository.git("rm", "-r", "--", directory)
            repository.check_scope()
            run_command(["just", "lint-changed"], repository.root, repository.environment)
            repository.git("commit", "--quiet", "-m", f"Reset mock website {slug}\n\n{marker}")
            commit = repository.git("rev-parse", "HEAD")
            try:
                with reset_guard(case_id):
                    repository.git("push", "--quiet", "origin", "HEAD:refs/heads/main")
                return {"commit": commit, "build_commits": commits}
            except RunnerCommandError:
                continue
    raise RunnerCommandError("Eigene Mock-Quelle konnte nicht atomar entfernt werden")


def purge_mock_preview(case_id):
    with reset_guard(case_id) as (case, _, customer):
        publication = published_website(case.slug)
        slug, customer_id = case.slug, customer.id
    with website_repository(slug, **runner_options()) as repository:
        if repository.git("ls-tree", "origin/main", "--", "all_websites/" + slug):
            raise ValueError("Mock-Quelle ist vor der Vorschau-Bereinigung wieder vorhanden")
        if publication is None:
            return
        trees, _ = own_source_versions(repository, customer_id)
        if publication["source_tree"] not in trees:
            raise ValueError("Aktive Vorschau gehört nicht zu einem eigenen Mock-Testbuild")
        repository.prepare()
        environment = publisher_environment(repository)
        if environment is None:
            raise ValueError("Begrenzter Vorschau-Publisher für Mock-Reset fehlt")
        confirmation = f"PURGE:{slug}:{publication['sequence']}:{publication['commit']}"
        with reset_guard(case_id):
            if published_website(slug) != publication:
                raise ValueError("Vorschau wurde vor dem Mock-Reset geändert")
            run_command(
                ["just", "purge-demo", slug, publication["commit"], str(publication["sequence"]), confirmation],
                repository.root,
                environment,
                timeout=120,
            )
        if published_website(slug) is not None:
            raise ValueError("Mock-Vorschau wurde nicht vollständig entfernt")
