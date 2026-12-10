import json
import os
import stat
from contextlib import nullcontext
from pathlib import Path

from flask import current_app
from sqlalchemy import text

from app.database import database
from app.website_pipeline_phases import phase_order


def private_artifact_directory(path):
    path.mkdir(mode=0o700, exist_ok=True)
    metadata = path.lstat()
    if path.resolve() != path or not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
        raise ValueError("Arbeitsverzeichnis muss ausschließlich seinem Runner gehören")
    return path


def build_artifact_directory(build_id, create=True):
    if type(build_id) is not int or not 0 < build_id <= 2147483647:
        raise ValueError("Arbeitsdateien benötigen eine gültige Auftragskennung")
    configured = current_app.config.get("WEBSITE_RUNNER_DIRECTORY")
    if not configured:
        raise ValueError("Persistentes Runner-Verzeichnis ist nicht konfiguriert")
    root = Path(configured)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("Runner-Verzeichnis benötigt einen absoluten unverknüpften Pfad")
    if create:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        private_artifact_directory(root)
    session = database.session()
    with nullcontext() if session.in_transaction() else session.begin():
        row = session.execute(
            text("SELECT c.target_id, b.update_request_id FROM website_builds b JOIN customers c ON c.id=b.customer_id WHERE b.id=:id"),
            {"id": build_id},
        ).one_or_none()
        identifier = None
        if row is not None and row.update_request_id is not None:
            from app.admin_change_identity import admin_change_job_id

            identifier = admin_change_job_id(build_id)
    if row is None:
        raise ValueError("Zugehöriger Lead oder Website-Build fehlt")
    lead = root / str(row.target_id)
    if create:
        private_artifact_directory(lead)
    action = "initiale_vorschau_erstellung" if row.update_request_id is None else "aenderung_" + str(row.update_request_id)
    if identifier:
        parent = private_artifact_directory(lead / "admin_aenderungen") if create else lead / "admin_aenderungen"
        return private_artifact_directory(parent / f"auftrag_{identifier}") if create else parent / f"auftrag_{identifier}"
    return private_artifact_directory(lead / action) if create else lead / action


def phase_artifact_directory(directory, number, phase):
    path = directory / "manifest.json"
    manifest = json.loads(path.read_text()) if path.exists() else {}
    if manifest.get("pipeline_policy") in {7, 8}:
        from app.website_project_results import project_phase_directory

        return project_phase_directory(directory, number, phase - 1, manifest["pipeline_policy"])
    count = 8
    if manifest.get("workflow") == "independent":
        order = phase_order({"policy": manifest.get("pipeline_policy", 3)})
        phase = {index + 1: position + 1 for position, index in enumerate(order)}.get(phase)
        count = len(order)
    if type(number) is not int or number < 1 or type(phase) is not int or phase not in range(1, count + 1):
        raise ValueError("Arbeitsdateien benötigen eine gültige Schleife und Phase")
    single_run = manifest.get("workflow") == "independent" and manifest.get("pipeline_policy", 1) >= 5
    iteration = directory if single_run else private_artifact_directory(directory / ("schleife_" + str(number)))
    for index in range(1, count + 1):
        private_artifact_directory(iteration / ("phase_" + str(index)))
    return iteration / ("phase_" + str(phase))
