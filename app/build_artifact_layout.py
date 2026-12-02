import json
import os
import stat
from pathlib import Path

from flask import current_app
from sqlalchemy import text

from app.database import database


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
    row = (
        database.session.connection()
        .execute(
            text("SELECT c.target_id, b.update_request_id FROM website_builds b JOIN customers c ON c.id=b.customer_id WHERE b.id=:id"),
            {"id": build_id},
        )
        .one_or_none()
    )
    if row is None:
        raise ValueError("Zugehöriger Lead oder Website-Build fehlt")
    lead = root / str(row.target_id)
    if create:
        private_artifact_directory(lead)
    action = "initiale_vorschau_erstellung" if row.update_request_id is None else "aenderung_" + str(row.update_request_id)
    return private_artifact_directory(lead / action) if create else lead / action


def phase_artifact_directory(directory, number, phase):
    path = directory / "manifest.json"
    independent = path.exists() and json.loads(path.read_text()).get("workflow") == "independent"
    if independent:
        phase = {1: 1, 2: 4, 3: 5, 4: 7, 5: 7, 6: 2, 7: 3, 8: 6, 9: 8}.get(phase)
    if type(number) is not int or number < 1 or type(phase) is not int or phase not in range(1, 9):
        raise ValueError("Arbeitsdateien benötigen eine gültige Schleife und Phase")
    iteration = private_artifact_directory(directory / ("schleife_" + str(number)))
    for index in range(1, 9):
        private_artifact_directory(iteration / ("phase_" + str(index)))
    return iteration / ("phase_" + str(phase))
