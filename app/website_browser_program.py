from copy import deepcopy

from app.agent_assessment import assess_source_functions
from app.function_plan_schema import function_plan_schema, strict_object
from app.function_step_kinds import assertions
from app.function_step_validation import validate_function_step
from app.website_browser_downloads import bind_browser_downloads, browser_download_materials
from app.website_browser_forms import bind_browser_forms, browser_form_materials
from app.website_planning_validation import validate_schema

inspection_step_kinds = {
    "click",
    "contextclick",
    "resize",
    "fill",
    "select",
    "check",
    "uncheck",
    "press",
    "hover",
    "drag",
    "wheel",
    "download",
    "form",
    "text",
    "value",
    "count",
    "visible",
    "hidden",
    "attribute",
    "range",
    "size",
    "frame",
    "url",
}


def browser_program_schema():
    step = deepcopy(function_plan_schema()["properties"]["cases"]["items"]["properties"]["steps"]["items"])
    step["properties"]["kind"]["enum"] = sorted(inspection_step_kinds)
    scenario = strict_object(
        {
            "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{0,63}$"},
            "description": {"type": "string", "minLength": 1, "maxLength": 1000},
            "widths": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "integer", "enum": [1440, 390]}},
            "covers": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "steps": {"type": "array", "minItems": 1, "maxItems": 48, "items": step},
        }
    )
    return strict_object({"cases": {"type": "array", "minItems": 1, "items": scenario}})


def iteration_browser_targets(context):
    results = context["results"]
    pages = results.get("5", {}).get("data", {}).get("design", {}).get("pages", [])
    plans = results.get("1", {}).get("data", {}).get("page_plans", {}).get("pages", {})
    targets = []
    for page in pages:
        plan = plans.get(page["id"], {}).get("plan")
        if not plan:
            raise ValueError("Aktueller Seitenplan fehlt: " + page["id"])
        requirements = ["page"] + ["section:" + entry["id"] for entry in plan["sections"]]
        requirements.extend(
            "function:" + function["id"] + ":state:" + str(index) for function in plan["functions"] for index, _ in enumerate(function["states"])
        )
        targets.append({"page": page, "plan": plan, "requirements": requirements})
    if not targets:
        raise ValueError("Aktuelle Seitenpläne für die Vorschauprüfung fehlen")
    if len({entry["page"]["path"] for entry in targets}) != len(targets):
        raise ValueError("Aktuelle Seitenpläne verwenden widersprüchliche Seitenpfade")
    return targets


def prepare_browser_program(context, target, workspace):
    downloads = browser_download_materials(context, target, workspace)
    forms = browser_form_materials(context, target)
    prompt = {
        "instructions": (
            "Leite innerhalb der aktuellen Prüfung ausführbare Playwright-Schritte für die angegebene aktuelle Vorschauseite ab. "
            "Prüfe den vollständigen Seitenplan einschließlich Abschnitten, Inhalten, Darstellung, Funktionen und sämtlichen Zuständen. "
            "Ab Schleife 2 bewerte ausschließlich die aktuellen Phasenergebnisse und ihre Anweisungen. "
            "covers muss sämtliche requirements vollständig zuordnen. Gib keine leeren oder bloßen body-visible-Scheinprüfungen zurück. "
            "Jede Interaktion benötigt vorab einen überprüften Ausgangszustand und danach konkrete Ergebnisprüfungen. "
            "Statische Inhalte dürfen mit reinen Assertions geprüft werden. widths ordnet jeden Fall den passenden Ansichten 1440 und/oder 390 zu. "
            "Prüfe gemeinsame Funktionen in beiden Ansichten, ausschließlich mobile oder Desktop-Bedienzustände nur in ihrer jeweiligen Ansicht. "
            "Verwende reine CSS-Selektoren und ausschließlich die erlaubten Schritte. value nennt exakte erwartete Werte oder Texte. "
            "attribute ist nur bei attribute/range gesetzt; url/resize besitzen keinen Selektor. Keine externen Navigationen oder echten Sendungen. "
            "Jede Position aus available_downloads benötigt einen download-Schritt mit ihrer Originalkennung unter value. "
            "Dieser Schritt prüft die tatsächliche heruntergeladene Datei und ihren Original-Dateinamen; eine href-Assertion reicht nicht. "
            "Jede Position aus available_forms benötigt einen form-Schritt mit ihrer Originalkennung unter value und einem Formularselektor. "
            "Er prüft die Originalfelder, löst die eigene CAPTCHA-Prüfung und leitet die echte Eingabe ausschließlich an den sicheren verify-Dienst. "
            "Dieser liefert die signierte Serverbestätigung ohne eine Nachricht zu speichern oder zu versenden. "
            "Leite Erwartungen aus dem aktuellen Plan ab; nutze den Code ausschließlich, um Elemente und Selektoren zu finden. "
            "Erfinde keinen bestandenen Zustand, führe keine Programme aus und ändere keine Dateien."
        ),
        "context": context,
        "target": target,
        "website_files": workspace.snapshot(),
        "available_downloads": downloads,
        "available_forms": forms,
    }
    result = assess_source_functions(prompt, browser_program_schema(), document_input=True)
    validate_schema(result, browser_program_schema())
    cases = result["cases"]
    identifiers = [entry["id"] for entry in cases]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Vorschauprüfung enthält doppelte Fallkennungen")
    covered = {item for case in cases for item in case["covers"]}
    if covered != set(target["requirements"]):
        raise ValueError("Vorschauprüfung muss alle aktuellen Abschnitte, Funktionen und Zustände vollständig abdecken")
    for case in cases:
        if len(set(case["widths"])) != len(case["widths"]):
            raise ValueError("Vorschauprüffall enthält doppelte Ansichtsbreiten")
        for step in case["steps"]:
            validate_function_step(step)
        if not any(step["kind"] in assertions for step in case["steps"]):
            raise ValueError("Vorschauprüfung benötigt konkrete überprüfbare Erwartungen")
        if any(step["kind"] not in assertions for step in case["steps"]):
            first = next(index for index, step in enumerate(case["steps"]) if step["kind"] not in assertions)
            last = max(index for index, step in enumerate(case["steps"]) if step["kind"] not in assertions)
            if not any(step["kind"] in assertions for step in case["steps"][:first]) or last == len(case["steps"]) - 1:
                raise ValueError("Vorschauinteraktionen benötigen geprüfte Ausgangs- und Ergebniszustände")
    return bind_browser_forms(bind_browser_downloads(result, downloads), forms)


def browser_page_payload(page, path):
    cases = [{**{key: entry[key] for key in ("id", "description", "steps", "widths")}, "path": path} for entry in page["program"]["cases"]]
    payload = {"path": path, "cases": cases}
    for key in ("downloads", "forms"):
        if key in page["program"]:
            payload[key] = page["program"][key]
    return payload
