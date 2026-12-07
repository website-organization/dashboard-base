import hashlib
import json
from pathlib import Path

from app.acceptance_tools import acceptance_tools
from app.job_deferred import JobDeferred
from app.source_function_inventory import inventory_digest


def technical_tooling(repository):
    identity = acceptance_tools(repository, "technical_cleanup")
    expected = json.loads((repository.root / "package.json").read_text())["devDependencies"]
    for package in ("eslint", "typescript", "prettier", "html-validate"):
        path = repository.root / "node_modules" / package / "package.json"
        actual = json.loads(path.read_text())
        if actual["version"] != expected[package]:
            raise ValueError("Technische Bereinigung benötigt die festgelegte Werkzeugversion: " + package)
        identity["installed/" + package] = hashlib.sha256(path.read_bytes()).hexdigest()
    root = Path(__file__).parent
    for path in root.glob("technical_cleanup*.py"):
        identity["cleanup/" + path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    if getattr(repository, "scope", None) is not None:
        identity["changed_files"] = inventory_digest(repository.scope)
        for name in ("admin_change_technical.py", "admin_change_type_check.py"):
            identity["cleanup/" + name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    return inventory_digest(identity)


def cleanup_release_matches(review, fingerprint, tooling):
    state = review.get("technical_cleanup", {})
    release = state.get("release", {})
    number = review.get("pipeline", {}).get("round")
    if not release or release.get("outer_round") != number or release.get("site_sha256") != fingerprint or release.get("tooling_sha256") != tooling:
        return False
    run = str(release["run"])
    nodes = state.get("nodes", {})
    candidate = nodes.get(run + ":round", {})
    if candidate.get("site_sha256") != fingerprint or candidate.get("tooling_sha256") != tooling:
        return False
    if nodes.get(run + ":check", {}).get("status") != "PASSED" or nodes.get("0:phase", {}).get("status") != "PASSED":
        return False
    return all(nodes.get(run + ":check:" + name, {}).get("status") == "PASSED" for name in ("lint", "typescript", "formatting", "bounds"))


def require_technical_release(progress, repository, workspace):
    try:
        valid = cleanup_release_matches(progress.state, workspace.fingerprint(), technical_tooling(repository))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise JobDeferred("TECHNICAL_CLEANUP_PENDING", 30) from error
    if not valid:
        raise JobDeferred("TECHNICAL_CLEANUP_PENDING", 1)
    return {"technical_cleanup": "PASSED"}
