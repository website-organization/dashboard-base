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


def valid_result(record, case=False):
    if not isinstance(record, dict) or not {"name", "status", "duration_ms", "message"} <= record.keys():
        return False
    statuses = {"PASSED", "FAILED", "SKIPPED"} if case else {"PASSED", "FAILED"}
    return (
        isinstance(record["name"], str)
        and bool(record["name"])
        and record["status"] in statuses
        and type(record["duration_ms"]) is int
        and record["duration_ms"] >= 0
        and (record["message"] is None or isinstance(record["message"], str))
        and (not case or record.get("kind") in {"EXAMPLE", "PARAMETERIZED", "PROPERTY_EXAMPLE"})
    )


def isolated_unit(identifier):
    if identifier not in unit_tests:
        raise ValueError("Unbekannter Unit-Test")
    template = {
        "id": identifier,
        "name": unit_tests[identifier][0],
        "status": "FAILED",
        "message": "Isolierte Unit-Prüfung konnte nicht vollständig ausgeführt werden.",
        "cases": [],
    }
    started = time.monotonic()

    def failure(message=None):
        return {**template, "message": message or template["message"], "duration_ms": max(0, round((time.monotonic() - started) * 1000))}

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
            return failure("Unit-Prozess fehlgeschlagen: " + result.stderr.decode(errors="replace")[-4000:])
        record = json.loads(result.stdout)
        if not valid_result(record) or record.get("id") != identifier or not isinstance(record.get("cases"), list):
            return failure()
        if any(not valid_result(case, case=True) for case in record["cases"]):
            return failure()
        if record["status"] == "PASSED" and (not record["cases"] or any(case.get("status") != "PASSED" for case in record["cases"])):
            return failure()
        return {**record, "duration_ms": max(0, round((time.monotonic() - started) * 1000))}
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, AttributeError):
        return failure()
