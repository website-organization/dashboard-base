from app.function_step_kinds import assertions
from app.function_step_validation import validate_function_step

verified_actions = {"download", "form"}


def validate_browser_case(case):
    if len(set(case["widths"])) != len(case["widths"]):
        raise ValueError("Prüffall enthält doppelte Ansichtsbreiten")
    for index, step in enumerate(case["steps"]):
        try:
            validate_function_step(step)
        except ValueError as error:
            raise ValueError(f"Schritt {index + 1} ({step['kind']}): {error}") from error
    steps = case["steps"]
    if not any(step["kind"] in assertions | verified_actions for step in steps):
        raise ValueError("Prüffall benötigt konkrete überprüfbare Erwartungen")
    if all(step["kind"] == "visible" and step["selector"] in {"body", "html", "*"} for step in steps):
        raise ValueError("Eine bloß sichtbare Seitenhülle belegt keine Stichprobe")
    first = next((index for index, step in enumerate(steps) if step["kind"] not in assertions), None)
    if first is not None:
        if not any(step["kind"] in assertions for step in steps[:first]):
            raise ValueError(f"Vor Schritt {first + 1} ({steps[first]['kind']}) fehlt eine Prüfung des Ausgangszustands")
        if steps[-1]["kind"] not in assertions | verified_actions:
            raise ValueError(f"Nach Schritt {len(steps)} ({steps[-1]['kind']}) fehlt eine konkrete Ergebnisprüfung")


def validate_browser_cases(cases, target):
    known = set()
    for case in cases:
        try:
            if case["id"] in known:
                raise ValueError("Doppelte Fallkennung")
            known.add(case["id"])
            if not set(case["covers"]) <= set(target["requirements"]):
                raise ValueError("covers enthält Kennungen außerhalb der ausgewählten Seite")
            validate_browser_case(case)
        except ValueError as error:
            raise ValueError(f"Seite {target['page']['path']}, Prüffall {case['id']}: {error}") from error
