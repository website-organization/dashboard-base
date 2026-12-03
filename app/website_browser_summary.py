import hashlib
from uuid import uuid4

from app.website_browser_plan import browser_plan_elements
from app.website_browser_program import iteration_browser_targets
from app.website_inspection_prompts import category_instructions
from app.website_inspection_sampling import assess_inspection, inspection_instructions_context, selected_browser_target
from app.website_inspection_stages import category_schema, classified_findings, complete_inspection_result
from app.website_instruction_inspection import instruction_inspection_schema, instruction_targets
from app.website_planning_validation import validate_schema


def browser_inspection_materials(state, workspace):
    images, pages = [], {}
    for identifier, page in state["pages"].items():
        captures = []
        for capture in page.get("captures", []):
            offset = len(images)
            observed = capture["observed"]
            for image in capture["images"]:
                path = (workspace.directory / image["path"]).resolve()
                if not path.is_relative_to(workspace.directory.resolve()):
                    raise ValueError("Vorschau-Bildbeleg liegt außerhalb des eigenen Projekts")
                content = path.read_bytes()
                if len(content) != image["bytes"] or hashlib.sha256(content).hexdigest() != image["sha256"]:
                    raise ValueError("Vorschau-Bildbeleg wurde nach seiner Aufnahme verändert")
                images.append(content)
            captures.append({**observed, "images": [{**entry, "image": entry["image"] + offset} for entry in observed["images"]]})
        pages[identifier] = {"program": page["program"], "proof": page.get("proof"), "captures": captures}
    return pages, images


def complete_project_browser(context, state, inherited, workspace):
    current = inspection_instructions_context(context, (2,))
    targets = instruction_targets(current, "implementation")
    elements = browser_plan_elements(state["pages"], inherited)
    pages, images = browser_inspection_materials(state, workspace)
    required = [finding for page in state["pages"].values() for finding in page.get("findings", [])]
    schema = category_schema(instruction_inspection_schema(targets), elements)
    candidate = assess_inspection(
        {
            "inspection_stage": "CHECK",
            "instructions": (
                "Prüfe die tatsächlichen Playwright-Belege gegen das aktuelle Design und Mapping ausschließlich für die festgelegte Prüfliste. "
                "Inspiziere die beigefügten Bilder tatsächlich. Prüfe, ob die Assertions das beabsichtigte Verhalten belegen. "
                "Ausschnitte belegen ausschließlich ihren ausgewiesenen Bereich; nicht ausgewählte Bereiche sind ungeprüft und allein kein Fehler. "
                "Ab Schleife 2 prüfe ausschließlich die aktuellen Anweisungen. required_errors sind bereits durch Playwright nachgewiesene "
                "Fehler; ihre element_ids müssen unter findings erhalten bleiben. Löse übernommene Fehler nur anhand konkreter aktueller Belege. "
                + category_instructions
            ),
            "context": current,
            "targets": [
                selected_browser_target(target, state["pages"][target["page"]["id"]]["program"])
                for target in iteration_browser_targets(context)
                if target["page"]["id"] in state["pages"]
            ],
            "elements": elements,
            "browser": pages,
            "inherited": inherited,
            "required_errors": required,
            "required_instruction_checks": targets,
            "required_image_inspection": bool(images),
        },
        schema,
        image_documents=images,
        document_input=True,
    )
    validate_schema(candidate, schema)
    resolutions = {entry["id"]: entry for entry in candidate["resolutions"]}
    if set(resolutions) != {entry["id"] for entry in inherited}:
        raise ValueError("Vorschauprüfung muss jeden übernommenen Hinweis einordnen")
    findings = classified_findings(inherited, resolutions)
    findings.extend({"id": uuid4().hex, "status": "OPEN", **entry} for entry in candidate["findings"])
    required_ids = {identifier for entry in required for identifier in entry["element_ids"]}
    actual_ids = {identifier for entry in findings if entry["status"] == "OPEN" for identifier in entry["element_ids"]}
    if not required_ids <= actual_ids:
        raise ValueError("Nachgewiesene Playwright-Fehler dürfen nicht als Hinweis oder Notiz verschwinden")
    result = {
        "status": "FAILED" if actual_ids else "PASSED",
        "findings": findings,
        "instruction_checks": candidate.get("instruction_checks", {}),
        "pages": state["pages"],
        "sample": {"mode": "SAMPLE", "page_ids": list(state["pages"]), "pages": {key: page["sample"] for key, page in state["pages"].items()}},
    }
    return complete_inspection_result(result, elements, candidate)
