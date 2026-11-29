import re
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from flask import current_app

from app.acceptance_release import check_release
from app.build_fencing import build_publication_guard
from app.database import database
from app.local_preview_configuration import local_preview_enabled
from app.models import WebsiteBuild
from app.preview_release import prepare_checked_release
from app.preview_requirements import required_artifact_checks
from app.runner_commands import run_command
from app.website_publication import PublicationUnavailable, published_website
from app.worker import IntegrationUnavailable


def publisher_environment(repository):
    if local_preview_enabled():
        return repository.environment
    identity = current_app.config.get("WEBSITE_PUBLISH_KEY_FILE")
    hosts = current_app.config.get("WEBSITE_PUBLISH_HOSTS_FILE")
    if not identity and not hosts:
        return None
    if not identity or not hosts:
        raise IntegrationUnavailable("Publisher-Schlüssel und bekannte Hostschlüssel gemeinsam konfigurieren")
    for name, private in [(identity, True), (hosts, False)]:
        path = Path(name)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise IntegrationUnavailable("Reguläre begrenzte Publisher-Zugangsdatei fehlt")
        if private and path.stat().st_mode & 0o077:
            raise IntegrationUnavailable("Publisher-Schlüssel benötigt private Dateirechte")
    return {
        **repository.environment,
        "WEBSITES_SSH_HOST": current_app.config["WEBSITE_PUBLISH_HOST"],
        "WEBSITES_SSH_USER": current_app.config["WEBSITE_PUBLISH_USER"],
        "WEBSITES_SSH_PORT": current_app.config["WEBSITE_PUBLISH_PORT"],
        "WEBSITES_STORAGE": current_app.config["WEBSITE_PUBLISH_STORAGE_DIRECTORY"],
        "WEBSITES_SSH_KEY_FILE": str(identity),
        "WEBSITES_SSH_HOST_KEYS_FILE": str(hosts),
    }


def publish_checked_preview(progress, repository, commit):
    environment = publisher_environment(repository)
    if environment is None:
        return
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Gepushte Commit-Version erforderlich")
    progress.verify()
    build = database.session.get(WebsiteBuild, progress.build_id)
    if build is None:
        raise PublicationUnavailable("Geprüfter Website-Build fehlt")
    if any(progress.state.get("checks", {}).get(name) != "PASSED" for name in required_artifact_checks(build)):
        raise PublicationUnavailable("Ungeprüfte Website darf nicht als Vorschau veröffentlicht werden")
    if repository.git("merge-base", commit, "origin/main") != commit:
        raise PublicationUnavailable("Vorschau-Commit ist nicht auf dem Hauptbranch verfügbar")
    if repository.git("rev-parse", "HEAD") != commit:
        repository.git("checkout", "--detach", commit)
    started = monotonic()
    expected = check_release(progress, repository, commit, lambda: prepare_checked_release(progress, repository, commit))
    sequence = str(expected["sequence"])
    active = published_website(repository.slug)
    if active and (active["sequence"] > int(sequence) or active["sequence"] == int(sequence) and active["commit"] != commit):
        raise PublicationUnavailable("Eine neuere Vorschau oder eine widersprüchliche Version ist bereits aktiv")
    with build_publication_guard(progress):
        if local_preview_enabled():
            command = [
                ".venv/bin/python",
                "scripts/publish.py",
                repository.slug,
                commit,
                str(current_app.config["WEBSITE_STORAGE_DIRECTORY"]),
                sequence,
            ]
        else:
            command = ["just", "publish-site", repository.slug, commit, sequence]
        run_command(command, repository.root, environment, timeout=120)
    publication = published_website(repository.slug)
    if not publication or any(publication.get(key) != expected[key] for key in ["slug", "commit", "sequence", "source_tree"]):
        raise PublicationUnavailable("Atomare Vorschau-Veröffentlichung ist noch nicht bestätigt")
    confirmed = datetime.now(UTC)
    generated = progress.state.get("generated_at")
    try:
        elapsed = (confirmed - datetime.fromisoformat(generated)).total_seconds() if isinstance(generated, str) else None
    except (TypeError, ValueError):
        elapsed = None
    progress.save(
        "PREVIEW_PUBLISHED",
        fast_publication={
            **publication,
            "confirmed_at": confirmed.isoformat(),
            "duration_seconds": round(monotonic() - started, 3),
            "seconds_from_generated": round(elapsed, 3) if elapsed is not None and elapsed >= 0 else None,
        },
    )
