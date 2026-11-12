import re


def check_review_evidence(required, report, execution):
    if not isinstance(required, dict) or not isinstance(required.get("id"), str) or type(required.get("cases")) is not int or required["cases"] < 1:
        return False
    if not isinstance(report, dict) or report.get("status") != "PASSED" or not isinstance(report.get("checks"), list):
        return False
    if not execution.get("available") or not execution.get("executed_lines") or required["id"] not in execution.get("executed_by", []):
        return False
    checks = [check for check in report["checks"] if isinstance(check, dict) and check.get("id") == required["id"]]
    if len(checks) != 1 or checks[0].get("status") != "PASSED":
        return False
    cases = checks[0].get("cases")
    return (
        isinstance(cases, list)
        and len(cases) >= required["cases"]
        and all(isinstance(case, dict) and case.get("status") == "PASSED" for case in cases)
    )


def source_review(function, reviews, hashes, reports):
    key = (function["repository"], function["path"], function["function"])
    review = reviews.get(key)
    if review is None:
        return {"status": "PARTIAL_BEHAVIOR_REVIEW" if function["behavior_plans"] else "REQUIRES_BEHAVIOR_REVIEW"}
    result = {"status": "REVIEW_EVIDENCE_INCOMPLETE", "decision": review}
    if not isinstance(review.get("reason"), str) or not review["reason"].strip():
        return result
    if not isinstance(review.get("limits"), list) or any(not isinstance(value, str) or not value.strip() for value in review["limits"]):
        return result
    uncovered = review.get("uncovered_reason")
    if uncovered is not None and (not isinstance(uncovered, str) or not uncovered.strip()):
        return result
    expected = review.get("hashes")
    if not isinstance(expected, dict) or function["path"] not in expected:
        return result
    for path, digest in expected.items():
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            return result
        if hashes.get((function["repository"], path)) != digest:
            return {**result, "status": "REVIEW_OUTDATED"}
    evidence = review.get("evidence")
    if not isinstance(evidence, dict) or not evidence:
        return result
    for classification, required in evidence.items():
        execution = function["separate_execution_evidence"].get(classification, {})
        report = reports.get(classification)
        if not isinstance(report, dict) or report.get("sources_unchanged") is not True or not isinstance(report.get("source_hashes"), dict):
            return result
        if any(report["source_hashes"].get(path) != digest for path, digest in expected.items()):
            return result
        if not isinstance(required, list) or not required:
            return result
        if not all(check_review_evidence(check, report, execution) for check in required):
            return result
        if (execution.get("missing_lines") or execution.get("missing_branches")) and not review.get("uncovered_reason"):
            return result
    return {**result, "status": "REVIEWED_WITH_RECORDED_LIMITS" if review["limits"] or review.get("uncovered_reason") else "REVIEWED"}
