import hashlib
import json
from collections import Counter
from pathlib import Path

from app.source_review import source_review
from app.test_coverage_mapping import function_execution
from test_plan.critical import behaviors
from test_plan.source_reviews import reviews


def main():
    directory = Path(".local/agent-manual")
    inventory = json.loads((directory / "goal-unit-source-inventory.json").read_text())
    reports = {}
    results = {}
    for classification in ["unit", "integration", "process", "media"]:
        path = Path(".local/test-reports", classification, "coverage.json")
        reports[classification] = json.loads(path.read_text()) if path.is_file() else {"files": {}}
        path = Path(".local/test-reports", classification, "report.json")
        results[classification] = json.loads(path.read_text()) if path.is_file() else {}
    roots = {
        "dashboard-base": Path.cwd(),
        "bievjucs-websites-devops": Path("test-sources/hosting"),
        "bievjucs-websites": Path("test-sources/websites"),
        "dashboard-devops": Path.cwd().parent / "dashboard-devops",
    }
    hashes = {}
    for (repository, _, _), review in reviews.items():
        for source in review["hashes"]:
            path = roots[repository] / source
            if path.is_file():
                hashes[(repository, source)] = hashlib.sha256(path.read_bytes()).hexdigest()
    records = []
    for function in inventory["functions"]:
        prefix = "" if function["repository"] == "dashboard-base" else ".test-assets/"
        if function["repository"] == "bievjucs-websites":
            prefix += "websites/"
        path = prefix + function["path"]
        executions = {kind: function_execution(coverage, path, function["name"]) for kind, coverage in reports.items()}
        measured = executions["unit"]
        matched = [entry["id"] for entry in behaviors if function["path"] in entry["sources"]]
        record = {
            "repository": function["repository"],
            "path": function["path"],
            "function": function["name"],
            "behavior_plans": matched,
            "executed_by": measured["executed_by"],
            "coverage": measured["coverage"],
            "missing_lines": measured["missing_lines"],
            "missing_branches": measured["missing_branches"],
            "separate_execution_evidence": executions,
            "integration_review_signals": function["signals"],
        }
        review = source_review(record, reviews, hashes, results)
        record.update(review_status=review["status"], review_decision=review.get("decision"))
        records.append(record)
    report = {
        "status": "IN_PROGRESS_NOT_A_COMPLETENESS_CLAIM",
        "behavior_plans": behaviors,
        "functions": records,
        "review_counts": dict(Counter(record["review_status"] for record in records)),
        "coverage_scope": "Own Python app and pinned controller sources, excluding test cases; actual per-function test contexts are retained.",
        "separate_integration_coverage": ".local/test-reports/integration/coverage.json",
        "separate_media_tool_coverage": ".local/test-reports/media/coverage.json",
        "separate_actual_process_coverage": ".local/test-reports/process/coverage.json",
        "frontend_line_branch_coverage": ".local/test-reports/frontend/coverage/coverage-final.json",
        "frontend_file_summary": ".local/test-reports/frontend/coverage/coverage-summary.json",
        "remaining": [
            "Review remaining behavior groups and their meaningful input/state classes.",
            "Implement all required unit and correctly classified integration checks, including hosting/controller and frontend gaps.",
            "Close meaningful uncovered branches or record a concrete source-level reason; no blanket coverage exemption.",
        ],
    }
    destination = directory / "goal-unit-behavior-gap-report.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({"status": report["status"], "behaviors": len(behaviors), "functions": len(records), "review": report["review_counts"]}))


if __name__ == "__main__":
    main()
