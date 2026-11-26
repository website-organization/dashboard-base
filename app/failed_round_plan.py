from copy import deepcopy
from datetime import UTC, datetime

from app.acceptance_contract import checks
from app.acceptance_methods import methods
from app.acceptance_report import acceptance_report, digest, finish_check
from app.source_function_inventory import source_function_inventory
from app.source_routes import page_routes
from app.website_pipeline_state import pipeline_phase


def failed_round_plan(progress, workspace, feedback):
    pipeline = deepcopy(progress.state["pipeline"])
    if pipeline.get("rounds"):
        phase = pipeline["rounds"][-1]["phases"][str(pipeline["phase"])]
        phase.update(status="FAILED", finished_at=datetime.now(UTC).isoformat())
    progress.save("IMPLEMENTATION_FINDINGS", pipeline=pipeline, implementation_feedback=feedback)
    pipeline_phase(progress, 3)
    source = progress.state.get("source", {})
    routes = page_routes(source) if source.get("pages") else {}
    originals, function_plans = [], {}
    try:
        inventory = source_function_inventory(source)
    except (ValueError, KeyError, TypeError):
        inventory = {"pages": [], "capture_complete": False}
    capabilities = {entry["source_page"]: entry["capabilities"] for entry in inventory["pages"]}
    for index, page in enumerate(source.get("pages", [])):
        path = routes[page["url"]]
        originals.append(
            {
                "source_page": index,
                "source_url": page["url"],
                "path": path,
                "language": page.get("language"),
                "viewports": [1440, 390],
                "present": (workspace.site / path).is_file(),
                "original_reference": f"source.pages[{index}]",
                "plan_reference": f"rebuild_plan.pages.{index}",
            }
        )
        saved_plan = progress.state.get("acceptance", {}).get("plan", {})
        if saved_plan.get("identity", {}).get("website") == workspace.fingerprint():
            previous = saved_plan.get("function_plans", {}).get(str(index))
        else:
            previous = None
        function_plans[str(index)] = previous or {
            "cases": [{"id": f"{index}:{name}", "path": path, "description": expected} for name, (_, _, expected) in checks.items()],
            "required_capabilities": capabilities.get(index, []),
            "execution_ready": False,
            "reason": "Verbindliche Browserfälle benötigen den erfolgreich gebauten Stand dieser Seite.",
        }
    report = acceptance_report(progress.state)
    report = finish_check(report, "implementation", "FAILED", feedback, feedback)
    report["plan"] = {
        "policy": 1,
        "complete": False,
        "coverage_complete": inventory.get("capture_complete") is True,
        "execution_ready": False,
        "identity": {"original": digest(source), "rebuild": digest(progress.state.get("rebuild_plan")), "website": workspace.fingerprint()},
        "originals": originals,
        "function_plans": function_plans,
        "implementation_findings": feedback,
        "unapplied_candidate": feedback.get("unapplied_candidate"),
        "checks": [
            {"id": name, "required": True, "dependencies": list(dependencies), "expected": expected, "method": methods[name]}
            for name, (_, dependencies, expected) in checks.items()
        ],
    }
    evidence = {
        "execution": "COMPLETED",
        "plan_created": True,
        "coverage_complete": report["plan"]["coverage_complete"],
        "execution_ready": False,
        "reason": "Prüfplan angelegt; ausführbare Browserfälle benötigen einen vollständig übernommenen Build",
    }
    report = finish_check(report, "test_plan", "BLOCKED", evidence)
    progress.save("ACCEPTANCE_PLANNED", acceptance=report)
    pipeline = deepcopy(progress.state["pipeline"])
    pipeline["rounds"][-1]["phases"]["3"].update(status="BLOCKED", finished_at=datetime.now(UTC).isoformat())
    progress.save("ACCEPTANCE_PLANNED", pipeline=pipeline)
    pipeline_phase(progress, 4)
