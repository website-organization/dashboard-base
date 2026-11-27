from copy import deepcopy

from app.acceptance_contract import checks
from app.acceptance_methods import methods
from app.acceptance_report import acceptance_report, digest
from app.source_routes import page_routes


def prepare_acceptance_plan(progress, workspace):
    source = progress.state.get("source", {})
    pages = source.get("pages", [])
    routes = page_routes(source) if pages else {}
    originals = [
        {
            "source_page": index,
            "source_url": page["url"],
            "path": routes[page["url"]],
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
        "website": workspace.fingerprint(),
        "functions": digest(progress.state.get("function_planning")),
    }
    function_planning = progress.state.get("function_planning", {})
    functions_complete = function_planning.get("complete") is True
    functions_complete = functions_complete and set(function_planning.get("pages", {})) == {str(index) for index in range(len(pages))}
    plan = {
        "policy": 1,
        "identity": identity,
        "originals": originals,
        "artifact": artifact,
        "function_plans": deepcopy(function_planning.get("pages", {})),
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
        "blocked_pages": function_planning.get("blocked_pages", {}),
        "complete": bool(pages and functions_complete),
        "execution_ready": bool(function_planning.get("pages")),
    }
    report = acceptance_report(progress.state)
    report["plan"] = plan
    progress.save("ACCEPTANCE_PLANNED", acceptance=report)
    return plan


def bind_acceptance_artifact(progress, repository):
    report = acceptance_report(progress.state)
    plan = deepcopy(report["plan"])
    artifact = repository.validated_release
    plan["artifact"] = artifact
    plan["identity"].update(artifact=artifact["identity"], artifact_files=digest(artifact["files"]))
    report["plan"] = plan
    progress.save("ACCEPTANCE_ARTIFACT_BOUND", acceptance=report)
