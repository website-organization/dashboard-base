from datetime import UTC, datetime
import copy
import hashlib
import json

from app.acceptance_contract import checks
from app.acceptance_methods import methods


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def acceptance_report(review):
    report = copy.deepcopy(review.get("acceptance") or {"policy": 1, "checks": {}, "history": [], "round": 0})
    for name, (label, dependencies, expected) in checks.items():
        entry = report["checks"].setdefault(name, {"status": "PENDING", "findings": [], "reused": False})
        entry.update(id=name, label=label, dependencies=list(dependencies), expected=expected, method=methods[name])
        entry["waiting_for"] = [key for key in dependencies if report["checks"].get(key, {}).get("status") != "PASSED"]
    report["status"] = (
        "FAILED"
        if any(entry["status"] in {"FAILED", "BLOCKED"} for entry in report["checks"].values())
        else "PASSED"
        if all(entry["status"] == "PASSED" for entry in report["checks"].values())
        else "PENDING"
    )
    return report


def check_fingerprint(review, workspace, name, tools):
    files = workspace.snapshot()
    if name in {"capture", "planning"}:
        files = []
    if name in {"formatting", "lint"}:
        files = [entry for entry in files if entry["path"].endswith((".html", ".css", ".ts", ".tsx", ".json"))]
    context = (
        {}
        if name in {"formatting", "lint", "static_media_references"}
        else {
            key: review.get(key)
            for key in (
                "source",
                "rebuild_plan",
                "update_plan",
                "media_plan",
                "media_library",
                "source_downloads",
                "catalog_bindings",
                "map_bindings",
            )
        }
    )
    if name == "capture":
        context = {key: review.get(key) for key in ("source", "original_snapshot", "original_audit", "original_resources")}
    elif name == "planning":
        context = {key: review.get(key) for key in ("source", "rebuild_plan", "update_plan", "original_catalogue")}
    if name in {"test_plan", "built_downloads"}:
        context["artifact"] = review.get("validated_artifact")
    phase = {"capture": 0, "planning": 1, "implementation": 2, "test_plan": 3}.get(name)
    if phase is not None:
        context["phase"] = phase
    return digest({"policy": 2, "files": files, "context": context, "tools": tools})


def prepare_check(review, name, fingerprint):
    report = acceptance_report(review)
    entry = report["checks"][name]
    dependencies_passed = all(report["checks"][key]["status"] == "PASSED" for key in entry["dependencies"])
    valid = entry.get("fingerprint") == fingerprint and entry["status"] == "PASSED" and dependencies_passed
    if not valid:
        if entry.get("fingerprint") != fingerprint or not dependencies_passed:
            invalidate_checks(report, name)
        entry.update(status="PENDING", fingerprint=fingerprint, reused=False, findings=[])
    else:
        entry["reused"] = True
    return report, valid


def invalidate_checks(report, name):
    pending, visited = [name], set()
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        entry = report["checks"][current]
        entry.update(status="PENDING", reused=False)
        pending.extend(key for key, value in report["checks"].items() if current in value["dependencies"])


def finish_check(report, name, status, evidence, feedback=None):
    if status != "PASSED":
        invalidate_checks(report, name)
    entry = report["checks"][name]
    entry.pop("blocked_reason", None)
    entry.update(status=status, evidence=evidence, checked_at=datetime.now(UTC).isoformat(), findings=[])
    if feedback:
        issues = feedback.get("issues") or [{"path": "Website", "code": feedback.get("step", name)}]
        entry["feedback"] = feedback
        entry["findings"] = [
            {"area": str(issue.get("path", "Website")), "evidence": json.dumps(issue, ensure_ascii=False), "expected": entry["expected"]}
            for issue in issues
        ]
    else:
        entry.pop("feedback", None)
        entry.pop("blocked_reason", None)
    return report


def correction_feedback(review):
    report = acceptance_report(review)
    failed = [entry for entry in report["checks"].values() if entry["status"] in {"FAILED", "BLOCKED"}]
    return {
        "step": "acceptance",
        "issues": [issue for entry in failed for issue in entry.get("feedback", {}).get("issues", [])],
        "checks": [{"id": entry["id"], "findings": entry["findings"]} for entry in failed],
    }
