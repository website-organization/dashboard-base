import fcntl
import json
import os
import stat
from contextlib import contextmanager

from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import build_artifact_directory, phase_artifact_directory


def planning_directory(build_id, number, create=False, phase=2):
    directory = build_artifact_directory(build_id, create=create)
    if create:
        return phase_artifact_directory(directory, number, phase)
    return directory / ("schleife_" + str(number)) / ("phase_" + str(phase))


def read_planning_progress(build_id, number, phase=2):
    try:
        path = planning_directory(build_id, number, phase=phase) / "planung_fortschritt.json"
        value = json.loads(read_artifact_file(path, maximum=16777216))
        return value if value.get("build_id") == build_id and value.get("round") == number else {}
    except FileNotFoundError:
        return {}


@contextmanager
def planning_progress_file(build_id, number, phase=2):
    directory = planning_directory(build_id, number, create=True, phase=phase)
    descriptor = os.open(directory / ".planung.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "a+b") as lock:
        metadata = os.fstat(lock.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
            raise ValueError("Planungsprotokoll benötigt eine private eigene Sperrdatei")
        fcntl.flock(lock, fcntl.LOCK_EX)
        value = read_planning_progress(build_id, number, phase) or {"build_id": build_id, "round": number, "scopes": {}}
        yield value
        write_artifact_file(directory / "planung_fortschritt.json", json_artifact(value))


def saved_planning_state(build_id, number):
    try:
        root = build_artifact_directory(build_id, create=False)
        if json.loads(read_artifact_file(root / "manifest.json")).get("build_id") != build_id:
            return {}
        return json.loads(read_artifact_file(planning_directory(build_id, number) / "ergebnis.json")).get("rebuild_plan", {})
    except FileNotFoundError:
        return {}
