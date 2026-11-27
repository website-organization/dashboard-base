from copy import deepcopy

from app.acceptance_contract import checks
from app.acceptance_criteria import criteria
from app.acceptance_methods import methods
from app.acceptance_report import acceptance_report, digest
from app.acceptance_tools import acceptance_tools
from app.agent_workspace import agent_workspace
from app.function_contracts import bind_function_contracts
from app.pipeline_round_actions import run_round_action
from app.source_routes import page_routes
from app.website_validation import SiteValidationError


def prepare_acceptance_plan(progress, workspace):
    source = progress.state.get("source", {})
    pages = source.get("pages", [])
    routes = run_round_action(progress, 3, "plan_routes", lambda: page_routes(source)) if pages else {}
    routes = routes or {}
    originals = [
        {
            "source_page": index,
            "source_url": page.get("url"),
            "path": routes.get(page.get("url")),
            "language": page.get("language"),
            "text": digest(page.get("text", [])),
            "links": digest(page.get("links", [])),
            "media": digest(page.get("media", [])),
            "forms": digest(page.get("forms", [])),
            "original_reference": f"source.pages[{index}]",
            "plan_reference": f"rebuild_plan.pages.{index}",
            "function_reference": f"function_planning.pages.{index}",
            "viewports": [1440, 390],
        }
        for index, page in enumerate(pages)
    ]
    artifact = progress.state.get("validated_artifact", {})
    identity = {
        "artifact": artifact.get("identity"),
        "artifact_files": digest(artifact.get("files", {})),
        "original": digest(source),
        "rebuild": digest(progress.state.get("rebuild_plan")),
        "update": digest(progress.state.get("update_plan")),
        "website": run_round_action(progress, 3, "plan_snapshot", workspace.fingerprint),
        "functions": digest(progress.state.get("function_planning")),
        "contracts": digest(progress.state.get("function_contracts")),
    }
    function_planning = progress.state.get("function_planning", {})
    functions_complete = function_planning.get("complete") is True
    functions_complete = functions_complete and set(function_planning.get("pages", {})) == {str(index) for index in range(len(pages))}
    plan = {
        "policy": 1,
        "criteria": list(criteria),
        "identity": identity,
        "originals": originals,
        "artifact": artifact,
        "function_plans": deepcopy(function_planning.get("pages", {})),
        "function_contracts": deepcopy(progress.state.get("function_contracts", {})),
        "media_quality": {
            "step": 5,
            "planned_in_step": 4,
            "viewports": [1440, 390],
            "pages": [entry["path"] for entry in originals],
            "criteria": ["Originalvergleich", "tatsächliche Darstellungsgröße", "Details und Proportionen", "Panoramaszenen und Zoom"],
            "repair": (
                "Erst alle ausführbaren Prüfungen abschließen, Befunde sammeln und danach die nächste Schleife starten; keine Dateien verändern."
            ),
        },
        "checks": [
            {
                "id": name,
                "required": True,
                "dependencies": list(dependencies),
                "expected": expected,
                "method": methods[name],
                "evidence": "Versionsgebundener Prüfbeleg einschließlich betroffener Dateien beziehungsweise Browsernachweise",
            }
            for name, (_, dependencies, expected) in checks.items()
        ],
        "blocked_pages": {
            **function_planning.get("blocked_pages", {}),
            **{
                str(index): {"reason": "Originalseitenroute oder ausführbarer Prüfplan fehlt"}
                for index, entry in enumerate(originals)
                if not entry["path"] or str(index) not in function_planning.get("pages", {})
            },
        },
        "complete": bool(
            pages
            and functions_complete
            and identity["website"]
            and all(entry["path"] for entry in originals)
            and len(progress.state.get("function_contracts", {})) == len(pages)
            and not any(entry["issues"] for entry in progress.state.get("function_contracts", {}).values())
        ),
        "execution_ready": bool(function_planning.get("pages")),
    }
    report = acceptance_report(progress.state)
    report["plan"] = plan
    progress.save("ACCEPTANCE_PLANNED", acceptance=report)
    return plan


def bind_acceptance_artifact(progress, repository):
    report = acceptance_report(progress.state)
    plan = deepcopy(report["plan"])
    with agent_workspace(repository.slug, repository.site) as workspace:
        fingerprint = workspace.fingerprint()
    if not plan["identity"].get("website") or fingerprint != plan["identity"]["website"]:
        issue = {"path": "Website", "code": "test-plan-source-changed", "message": "Website wurde nach der Prüfplanerstellung verändert"}
        raise SiteValidationError({"step": "test_plan", "issues": [issue]})
    tooling = report["plan"]["identity"].get("tooling")
    if tooling != acceptance_tools(repository):
        raise SiteValidationError(
            {
                "step": "test_plan",
                "issues": [
                    {"path": "Website", "code": "test-plan-tooling-changed", "message": "Build- und Prüfwerkzeuge wurden seit der Planung geändert"}
                ],
            }
        )
    artifact = repository.validated_release
    plan["identity"]["source_tree"] = artifact["identity"]["source_tree"]
    plan["artifact"] = artifact
    plan["identity"].update(artifact=artifact["identity"], artifact_files=digest(artifact["files"]))
    contracts = bind_function_contracts(progress.state)
    plan["function_contracts"] = contracts
    plan["identity"]["contracts"] = digest(contracts)
    report["plan"] = plan
    progress.save("ACCEPTANCE_ARTIFACT_BOUND", acceptance=report, function_contracts=contracts)


def prepare_static_acceptance_plan(progress, workspace):
    findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] == 3]
    return {
        "policy": 1,
        "criteria": list(criteria),
        "identity": {"website": run_round_action(progress, 3, "plan_snapshot", workspace.fingerprint)},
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
