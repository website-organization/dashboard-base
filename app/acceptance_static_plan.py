from app.acceptance_contract import checks
from app.acceptance_criteria import criteria
from app.acceptance_methods import methods
from app.acceptance_report import digest
from app.pipeline_round_actions import run_round_action


def prepare_static_acceptance_plan(progress, workspace):
    findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] == 3]
    return {
        "policy": 1,
        "criteria": list(criteria),
        "identity": {
            "website": run_round_action(progress, 3, "plan_snapshot", workspace.fingerprint),
            "technical_cleanup": digest(progress.state.get("technical_cleanup", {}).get("release")),
        },
        "complete": False,
        "execution_ready": False,
        "originals": [],
        "function_plans": {},
        "blocked_pages": {"browser": {"reason": "Browserplanung unvollständig", "findings": findings}},
        "checks": [
            {"id": name, "required": True, "dependencies": list(dependencies), "expected": expected, "method": methods[name]}
            for name, (_, dependencies, expected) in checks.items()
        ],
    }
