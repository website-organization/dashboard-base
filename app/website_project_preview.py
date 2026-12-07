import fcntl
import http.client
import json
import os
import signal
import socket
import subprocess
import time
from contextlib import suppress
from pathlib import Path

from app.admin_change_identity import website_code_directory
from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.job_deferred import JobDeferred
from app.models import Customer
from app.preview_address import preview_hostname
from app.preview_approval_state import latest_build


def project_preview_process(directory, record):
    identifier = record.get("pid")
    if type(identifier) is not int or identifier <= 0 or type(record.get("port")) is not int or not 1 <= record["port"] <= 65535:
        return False
    process = Path("/proc") / str(identifier)
    try:
        arguments = (process / "cmdline").read_bytes().split(b"\0")
        return (process / "cwd").resolve() == directory.resolve() and b"dev" in arguments and str(record["port"]).encode() in arguments
    except (OSError, ValueError):
        return False


def project_preview_ready(record):
    connection = http.client.HTTPConnection("127.0.0.1", record["port"], timeout=1)
    try:
        connection.request("HEAD", "/@vite/client")
        return connection.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def ensure_project_preview(progress, repository):
    directory = repository.workspace.directory
    path = directory / "vite.json"
    lock = os.open(directory / ".vite.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock, "a+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        record = json.loads(read_artifact_file(path)) if path.exists() else {}
        if not project_preview_process(repository.site, record):
            with socket.socket() as available:
                available.bind(("127.0.0.1", 0))
                port = available.getsockname()[1]
            environment = {**repository.environment, "WEBSITE_PREVIEW_HOST": preview_hostname(repository.slug)}
            with (directory / "vite.log").open("ab") as output:
                process = subprocess.Popen(
                    ["just", "dev", str(port)],
                    cwd=repository.root,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=output,
                    start_new_session=True,
                    umask=0o077,
                )
            record = {"pid": process.pid, "port": port, "build_id": progress.build_id, "slug": repository.slug}
            write_artifact_file(path, json_artifact(record))
        if not project_preview_ready(record):
            raise JobDeferred("WEBSITE_PREVIEW_PENDING", 2)
    return {"slug": repository.slug, "build_id": progress.build_id, "mode": "LIVE", "round": progress.state["pipeline"]["round"]}


def live_project_publication(slug):
    customer = database.session.query(Customer).filter_by(slug=slug).first()
    build = latest_build(customer) if customer else None
    if build is None or not (build.review_summary or {}).get("independent_website"):
        return None
    directory = build_artifact_directory(build.id, create=False)
    path = directory / "vite.json"
    if not path.exists():
        return None
    record = json.loads(read_artifact_file(path))
    site = website_code_directory(directory) if directory.parent.name == "admin_aenderungen" else directory / "website-code"
    if record.get("build_id") != build.id or record.get("slug") != slug or not project_preview_process(site, record):
        return None
    manifest = json.loads(read_artifact_file(directory / "manifest.json"))
    if manifest.get("build_id") != build.id:
        return None
    return {"slug": slug, "build_id": build.id, "mode": "LIVE", "round": manifest.get("round", 1)}


def live_project_endpoint(slug):
    publication = live_project_publication(slug)
    if not publication:
        return None
    directory = build_artifact_directory(publication["build_id"], create=False)
    return json.loads(read_artifact_file(directory / "vite.json"))["port"]


def stop_project_preview(build_id):
    directory = build_artifact_directory(build_id, create=False)
    path = directory / "vite.json"
    if not path.exists():
        return
    lock = os.open(directory / ".vite.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock, "a+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        record = json.loads(read_artifact_file(path))
        if record.get("build_id") != build_id:
            raise ValueError("Live-Vorschau gehört zu einem anderen Website-Auftrag")
        site = website_code_directory(directory) if directory.parent.name == "admin_aenderungen" else directory / "website-code"
        if project_preview_process(site, record):
            identifier = record["pid"]
            if os.getpgid(identifier) != identifier:
                raise ValueError("Live-Vorschau besitzt keine eigene Prozessgruppe")
            with suppress(ProcessLookupError):
                os.killpg(identifier, signal.SIGTERM)
            for _ in range(50):
                if not project_preview_process(site, record):
                    break
                time.sleep(0.1)
            if project_preview_process(site, record):
                with suppress(ProcessLookupError):
                    os.killpg(identifier, signal.SIGKILL)
        path.unlink(missing_ok=True)
