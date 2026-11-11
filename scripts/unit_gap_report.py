import json
from collections import Counter
from pathlib import Path

from test_plan.critical import behaviors


def main():
    directory = Path(".local/agent-manual")
    inventory = json.loads((directory / "goal-unit-source-inventory.json").read_text())
    coverage_path = Path(".local/test-reports/unit/coverage.json")
    coverage = json.loads(coverage_path.read_text()) if coverage_path.is_file() else {"files": {}}
    records = []
    for function in inventory["functions"]:
        path = function["path"] if function["repository"] == "dashboard-base" else ".test-assets/" + function["path"]
        measured = coverage["files"].get(path, {})
        measured = measured.get("functions", {}).get(function["name"], {})
        contexts = sorted({context for values in measured.get("contexts", {}).values() for context in values if context})
        matched = [entry["id"] for entry in behaviors if function["path"] in entry["sources"]]
        records.append(
            {
                "repository": function["repository"],
                "path": function["path"],
                "function": function["name"],
                "behavior_plans": matched,
                "executed_by": contexts,
                "coverage": measured.get("summary"),
                "missing_lines": measured.get("missing_lines", []),
                "missing_branches": measured.get("missing_branches", []),
                "review_status": "PARTIAL_BEHAVIOR_REVIEW" if matched else "REQUIRES_BEHAVIOR_REVIEW",
                "integration_review_signals": function["signals"],
            }
        )
    report = {
        "status": "IN_PROGRESS_NOT_A_COMPLETENESS_CLAIM",
        "behavior_plans": behaviors,
        "functions": records,
        "review_counts": dict(Counter(record["review_status"] for record in records)),
        "coverage_scope": "Own Python app and pinned controller sources, excluding test cases; actual per-function test contexts are retained.",
        "separate_integration_coverage": ".local/test-reports/integration/coverage.json",
        "separate_media_tool_coverage": ".local/test-reports/media/coverage.json",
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
