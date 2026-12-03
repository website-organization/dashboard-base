from app.website_inspection_trace import assess_inspection as assess_inspection


def inspection_instructions_context(context, phases=None):
    return {
        "round": context["round"],
        "instructions": [{key: value for key, value in entry.items() if key != "context_data"} for entry in context.get("instructions", [])],
        "results": {
            phase: {
                "instructions": [{key: value for key, value in entry.items() if key != "context_data"} for entry in result.get("instructions", [])]
            }
            for phase, result in context["results"].items()
            if phases is None or int(phase) in phases
        },
    }


def browser_sample_target(context, page, design, own, kinds):
    visible = {"TEXT", "LINK", "MEDIA", "FORM", "ELEMENT", "RENDERED_CONTROL", "PANORAMA", "PANORAMA_SCENE", "RENDERED_MEDIA"}
    candidates = [entry for entry in own["elements"] if kinds.get(entry["id"]) in visible]
    elements = candidates
    functions = own["functions"]
    requirements = ["page", *("element:" + entry["id"] for entry in elements), *("function:" + entry["id"] for entry in functions)]
    return {
        "page": page,
        "design": {**design, "pages": [{key: value for key, value in entry.items() if key != "links"} for entry in design["pages"]]},
        "mapping": {**own, "elements": elements, "functions": functions},
        "functions": functions,
        "requirements": requirements,
        "sample": {
            "mode": "CANDIDATES",
            "selected_elements": len(elements),
            "available_elements": len(candidates),
            "selected_functions": len(functions),
            "available_functions": len(own["functions"]),
        },
    }


def selected_browser_target(target, program):
    covered = {identifier for case in program["cases"] for identifier in case["covers"]}
    elements = [entry for entry in target["mapping"]["elements"] if "element:" + entry["id"] in covered]
    functions = [entry for entry in target["functions"] if "function:" + entry["id"] in covered]
    return {
        **target,
        "mapping": {**target["mapping"], "elements": elements, "functions": functions},
        "functions": functions,
        "requirements": sorted(covered),
        "sample": {**target["sample"], "mode": "SAMPLE", "selected_elements": len(elements), "selected_functions": len(functions)},
    }
