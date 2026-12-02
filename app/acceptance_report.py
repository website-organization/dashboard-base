import copy
import hashlib
import json
from datetime import UTC, datetime

from app.acceptance_check_scope import check_context_fields, check_file_scope
from app.acceptance_contract import checks_for
from app.acceptance_methods import methods


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def acceptance_report(review):
    report = copy.deepcopy(review.get("acceptance") or {"policy": 1, "checks": {}, "history": [], "round": 0})
    if review.get("pipeline", {}).get("technical_cleanup_policy"):
        for old in ("formatting", "lint"):
            report["checks"].pop(old, None)
    for name, (label, dependencies, expected) in checks_for(review).items():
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
    files = check_file_scope(review, workspace.snapshot(), name)
    context = {key: review.get(key) for key in check_context_fields(name)}
    if name == "media" and isinstance(context.get("response"), dict):
        context["response"] = {"files": [entry["path"] for entry in context["response"]["files"]], "delete": context["response"]["delete"]}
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
