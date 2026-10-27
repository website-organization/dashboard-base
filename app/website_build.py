from pathlib import Path

from flask import current_app

from app.agent_cli import generate_changes
from app.agent_context import build_context
from app.agent_workspace import agent_workspace
from app.build_progress import BuildProgress, build_lock
from app.repository_publish import WebsiteRepositoryConflict, publish_build, published_build
from app.source_crawl import collect_source
from app.website_repository import website_repository
from app.worker import IntegrationUnavailable


def runner_options():
    configuration = current_app.config
    directory = configuration.get("WEBSITE_RUNNER_DIRECTORY")
    if not directory:
        raise IntegrationUnavailable("Website-Runner ist nicht konfiguriert")
    location = Path(directory)
    if location.is_symlink():
        raise IntegrationUnavailable("Website-Runner benötigt einen eigenen privaten Speicher")
    location.mkdir(parents=True, exist_ok=True, mode=0o700)
    location.chmod(0o700)
    return {
        "directory": location,
        "repository": configuration["WEBSITE_REPOSITORY_URL"],
        "ssh_identity": configuration.get("WEBSITE_GIT_KEY_FILE"),
        "known_hosts": configuration.get("WEBSITE_GIT_HOSTS_FILE"),
    }


def generate_website(progress, repository, directory):
    source = repository.site if repository.site.exists() else None
    with agent_workspace(progress.brief["slug"], source, directory=directory) as workspace:
        fingerprint = workspace.fingerprint()
        if progress.state.get("base_fingerprint") not in {None, fingerprint}:
            raise WebsiteRepositoryConflict("Website-Quelle hat sich seit dem gespeicherten Build geändert")
        if "source" not in progress.state:
            progress.verify()
            original = collect_source(progress.brief["source_url"])
            progress.save("SOURCE_READY", source=original, base_fingerprint=fingerprint, base_sha=repository.git("rev-parse", "HEAD"))
        if "response" not in progress.state:
            progress.verify()
            response = generate_changes(
                workspace,
                {**progress.brief, "original_website": progress.state["source"]},
                binary=current_app.config["CODEX_BINARY"],
                authentication_directory=current_app.config.get("CODEX_HOME"),
                timeout=current_app.config["CODEX_TIMEOUT"],
            )
            workspace.apply(response)
            progress.save("GENERATED", response=response)
        else:
            workspace.apply(progress.state["response"])
        repository.receive(workspace)
    repository.prepare()
    checks = repository.check_build()
    progress.save("VALIDATED", checks=checks)


def create_website(payload):
    build_id, _ = build_context(payload)
    options = runner_options()
    with build_lock(build_id):
        progress = BuildProgress(payload)
        with website_repository(progress.brief["slug"], **options) as repository:
            commit = published_build(repository, progress.marker)
            if not commit:
                generate_website(progress, repository, options["directory"])
                commit = publish_build(
                    repository,
                    progress.marker,
                    progress.verify,
                    lambda value: progress.save("COMMITTED", commit_sha=value),
                )
            progress.complete(commit)
