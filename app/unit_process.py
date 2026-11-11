import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from app.admin_test_catalog import unit_tests


def unit_environment():
    node = shutil.which("node")
    path = os.defpath + (os.pathsep + str(Path(node).parent) if node else "")
    return {"PATH": path, "LANG": "C.UTF-8", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}


def isolated_unit(identifier):
    if identifier not in unit_tests:
        raise ValueError("Unbekannter Unit-Test")
    failure = {
        "id": identifier,
        "name": unit_tests[identifier][0],
        "status": "FAILED",
        "duration_ms": 0,
        "message": "Isolierte Unit-Prüfung konnte nicht vollständig ausgeführt werden.",
        "cases": [],
    }
    started = time.monotonic()
    try:
        result = subprocess.run(
            [sys.executable, "-m", "app.unit_command", identifier],
            cwd=Path(__file__).resolve().parent.parent,
            env=unit_environment(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=120,
            umask=0o077,
        )
        if result.returncode or len(result.stdout) > 8 * 1024 * 1024:
            return {**failure, "message": "Unit-Prozess fehlgeschlagen: " + result.stderr.decode(errors="replace")[-4000:]}
        record = json.loads(result.stdout)
        if not isinstance(record, dict) or record.get("id") != identifier or record.get("status") not in {"PASSED", "FAILED"}:
            return failure
        if type(record.get("duration_ms")) is not int or record["duration_ms"] < 0 or not isinstance(record.get("cases"), list):
            return failure
        if record["status"] == "PASSED" and (not record["cases"] or any(case.get("status") != "PASSED" for case in record["cases"])):
            return failure
        return {**record, "duration_ms": max(0, round((time.monotonic() - started) * 1000))}
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, AttributeError):
        return failure
