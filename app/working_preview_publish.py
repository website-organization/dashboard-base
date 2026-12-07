import hashlib
import json
import sys

from app.agent_workspace import agent_workspace
from app.build_fencing import build_publication_guard
from app.build_review_metadata import build_review_metadata
from app.local_preview_configuration import local_preview_enabled
from app.preview_publish import publisher_environment
from app.runner_commands import run_command
from app.source_function_components import shared_function_components
from app.website_publication import PublicationUnavailable, publication_root
from app.working_preview import working_publication


def publish_working_preview(progress, repository):
    progress.verify()
    with agent_workspace(repository.slug, repository.site) as workspace:
        source = workspace.fingerprint()
    identity = {
        "source": source,
        "components": shared_function_components(repository.root),
        "build_id": progress.build_id,
        "round": progress.state["pipeline"]["round"],
    }
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    version = digest[:40]
    environment = publisher_environment(repository)
    if environment is None:
        raise PublicationUnavailable("Publisher-Zugang für Arbeitsvorschau fehlt")
    run_command(["just", "build-working-site", repository.slug, version], repository.root, environment)
    number = str(progress.state["pipeline"]["round"])
    with build_publication_guard(progress):
        if local_preview_enabled():
            command = [
                sys.executable,
                "scripts/working_preview.py",
                repository.slug,
                version,
                str(publication_root()),
                str(progress.build_id),
                number,
                source,
            ]
        else:
            command = [sys.executable, "scripts/remote_release.py", "working", repository.slug, version, str(progress.build_id), number, source]
        run_command(command, repository.root, environment)
    publication = working_publication(repository.slug)
    if not publication or publication["commit"] != version or publication["build_id"] != progress.build_id:
        raise PublicationUnavailable("Arbeitsvorschau wurde nicht bestätigt")
    progress.save(progress.state["stage"], working_preview=publication)
    return publication


def working_preview_state(customer):
    from app.preview_approval_state import latest_build
    from app.website_project_preview_recovery import restore_project_preview
    from app.working_preview import working_candidate

    restore_project_preview(customer)
    publication = working_candidate(customer)
    build = latest_build(customer)
    if not publication or not build:
        return None
    review = build_review_metadata(build)
    phases = next((entry["phases"] for entry in review.get("pipeline", {}).get("rounds", []) if entry["number"] == publication["round"]), {})
    findings = review.get("pipeline", {}).get("status") == "COMPLETED" or any(
        phase.get("status") in {"FAILED", "BLOCKED"} for phase in phases.values()
    )
    return {
        **publication,
        "status_text": "Mit Befunden"
        if findings
        else "Geprüft"
        if review.get("pipeline", {}).get("status") == "PASSED"
        else "Noch nicht abschließend geprüft",
    }
