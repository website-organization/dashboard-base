import json
import shutil

from app.build_fencing import build_publication_guard
from app.preview_publish import publish_checked_preview
from app.preview_release import release_files
from app.repository_publish import publish_build, published_build
from app.runner_commands import run_command
from app.website_project_files import project_directories
from app.website_project_gate import require_project_workflow
from app.website_project_release_build import build_project_release
from app.website_project_workflow import run_project_workflow
from app.website_repository import website_repository


def unchanged_project_commit(repository):
    path = f"all_websites/{repository.slug}"
    repository.git("add", "-A", "--", path)
    if repository.git("diff", "--cached", "--name-only") or not repository.git("ls-tree", "HEAD", "--", path):
        return None
    return repository.git("rev-parse", "HEAD")


def project_release(progress, repository, commit):
    require_project_workflow(progress)
    cached = repository.validated_release
    root = repository.root / "dist" / repository.slug
    if cached and cached["identity"]["commit"] == commit:
        if release_files(root) != cached["files"]:
            raise ValueError("Veröffentlichungsartefakt wurde nach seinem Build verändert")
        return cached["identity"]
    repository.prepare()
    sequence = run_command(["just", "release-sequence", commit], repository.root, repository.environment).strip()
    if not sequence.isdecimal() or not 1 <= int(sequence) < 10**12:
        raise ValueError("Veröffentlichungsfolge ist ungültig")
    expected = {
        "version": 1,
        "slug": repository.slug,
        "commit": commit,
        "sequence": int(sequence),
        "source_tree": repository.git("rev-parse", f"{commit}:all_websites/{repository.slug}"),
    }
    environment = {**repository.environment, "SITE_RELEASE_COMMIT": commit, "SITE_RELEASE_SEQUENCE": sequence}
    build_project_release(repository, expected, environment)
    if json.loads((root / ".website-release.json").read_text()) != expected:
        raise ValueError("Veröffentlichungsartefakt gehört nicht zum aktuellen Website-Auftrag")
    repository.validated_release = {"identity": expected, "files": release_files(root)}
    repository.check_scope()
    checks = {**progress.state.get("checks", {}), "selective_build": "PASSED"}
    if progress.state.get("pipeline", {}).get("policy") not in {7, 8}:
        checks["technical_cleanup"] = "PASSED"
    progress.save("VALIDATED", checks=checks, validated_release=expected)
    return expected


def publish_website_project(progress, options):
    workspace, _ = run_project_workflow(progress)
    require_project_workflow(progress)
    with website_repository(progress.brief["slug"], **options) as repository:
        commit = published_build(repository, progress.marker)
        if not commit:
            if repository.site.exists():
                shutil.rmtree(repository.site)
            shutil.copytree(workspace.site, repository.site, ignore=shutil.ignore_patterns(*project_directories))
            repository.check_scope()
            repository.git("add", "--force", "--", f"all_websites/{repository.slug}/package-lock.json")
            commit = unchanged_project_commit(repository) or publish_build(
                repository,
                progress.marker,
                progress.verify,
                lambda value: progress.save("COMMITTED", commit_sha=value),
                lambda value: project_release(progress, repository, value),
                lambda: build_publication_guard(progress),
            )
        elif repository.git("rev-parse", "HEAD") != commit:
            repository.git("checkout", "--detach", commit)
        project_release(progress, repository, commit)
        publish_checked_preview(progress, repository, commit)
        tree = repository.git("rev-parse", f"{commit}:all_websites/{repository.slug}")
        progress.complete(commit, tree)
