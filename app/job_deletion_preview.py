import json
import re
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

from flask import current_app

from app.database import database
from app.job_preview_cleanup import remove_working_preview
from app.local_preview_configuration import local_preview_enabled
from app.models import Customer
from app.preview_publish import publisher_environment
from app.runner_commands import command_environment, run_command
from app.website_publication import PublicationUnavailable, publication_root


def delete_generation_preview(build, remaining):
    if not current_app.config.get("WEBSITE_STORAGE_DIRECTORY"):
        return
    customer = database.session.get(Customer, build.customer_id)
    if not customer:
        return
    if not any(other.id > build.id for other in remaining):
        remove_working_preview(build, customer.slug)
    if not build.commit_sha or any(other.commit_sha == build.commit_sha for other in remaining):
        return
    script = Path(__file__).resolve().parent.parent / "scripts" / "delete_generation_release.py"
    retained = json.dumps(sorted({other.commit_sha for other in remaining if other.commit_sha}))
    root = Path(current_app.config["WEBSITE_RUNNER_DIRECTORY"])
    environment = publisher_environment(SimpleNamespace(environment=command_environment(root)))
    if environment is None:
        raise PublicationUnavailable("Publisher-Zugang zum Entfernen der zugeordneten Vorschauversionen fehlt")
    if local_preview_enabled():
        arguments = [sys.executable, str(script), str(publication_root()), customer.slug, build.commit_sha, retained]
    else:
        host, user, port = (environment[name] for name in ("WEBSITES_SSH_HOST", "WEBSITES_SSH_USER", "WEBSITES_SSH_PORT"))
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", host) or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
            raise ValueError("Ungültiger Vorschau-Publisher")
        operation = shlex.join(["python3", "-c", script.read_text(), environment["WEBSITES_STORAGE"], customer.slug, build.commit_sha, retained])
        arguments = [
            "ssh",
            "-F",
            "/dev/null",
            "-i",
            current_app.config["WEBSITE_PUBLISH_KEY_FILE"],
            "-o",
            "UserKnownHostsFile=" + current_app.config["WEBSITE_PUBLISH_HOSTS_FILE"],
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "ConnectTimeout=20",
            "-p",
            str(port),
            user + "@" + host,
            operation,
        ]
    run_command(arguments, root, environment, timeout=120)
