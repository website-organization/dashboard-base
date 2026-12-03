from copy import deepcopy

from app.function_plan_schema import function_plan_schema, strict_object
from app.function_step_kinds import assertions
from app.function_step_validation import validate_function_step
from app.website_browser_downloads import bind_browser_downloads, browser_download_materials
from app.website_browser_forms import bind_browser_forms, browser_form_materials
from app.website_browser_payload import browser_page_payload as browser_page_payload
from app.website_inspection_sampling import assess_inspection, browser_sample_target, inspection_instructions_context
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
    design = results.get("5", {}).get("data", {}).get("design", {})
    mapping = results.get("6", {}).get("data", {}).get("mapping", {})
    pages = design.get("pages", [])
    assigned = {page["id"]: page for page in mapping.get("pages", [])}
    if not pages or set(assigned) != {page["id"] for page in pages}:
        raise ValueError("Vorschauprüfung benötigt sämtliche Zielseiten des aktuellen Designs und Mappings")
    kinds = mapping.get("element_kinds", {})
    targets = []
    for page in pages:
        own = assigned[page["id"]]
        if own["path"] != page["path"]:
            raise ValueError("Design und Mapping verwenden widersprüchliche Seitenpfade")
        targets.append(browser_sample_target(context, page, design, own, kinds))
    if len({entry["page"]["path"] for entry in targets}) != len(targets):
        raise ValueError("Aktuelles Design verwendet doppelte Seitenpfade")
    return targets


def browser_program_prompt(context, target, workspace, snapshot=None):
    downloads = browser_download_materials(context, target, workspace)
    forms = browser_form_materials(context, target)
    prompt = {
        "inspection_stage": "PLAN",
        "instructions": (
            "Lege selbst eine kleine sinnvolle Stichprobe fest und erstelle dazu ausführbare Playwright-Schritte. "
            "Wähle Seiten, Inhalte und Funktionen anhand des verbindlichen Designs und Mappings; der Code trifft keine Vorauswahl. "
            "Erstelle ausschließlich die Prüfliste. Prüfe jetzt noch keine Fehler und formuliere noch kein Ergebnis. "
            "Technische Bibliotheken und Herkunftseinträge sind keine eigenständigen Besucherfunktionen; erfinde dafür keine Interaktionen. "
            "Ab Schleife 2 bewerte ausschließlich die aktuellen Phasenergebnisse und ihre Anweisungen. "
            "Wähle selbst eine kleine sinnvolle Stichprobe aus requirements; covers nennt ausschließlich die ausgewählten Kennungen. Gib keine leeren oder bloßen body-visible-Scheinprüfungen zurück. "
            "Jede Interaktion benötigt vorab einen überprüften Ausgangszustand und danach konkrete Ergebnisprüfungen. "
            "Statische Inhalte dürfen mit reinen Assertions geprüft werden. widths ordnet jeden Fall den passenden Ansichten 1440 und/oder 390 zu. "
            "Prüfe gemeinsame Funktionen in beiden Ansichten, ausschließlich mobile oder Desktop-Bedienzustände nur in ihrer jeweiligen Ansicht. "
            "Verwende reine CSS-Selektoren und ausschließlich die erlaubten Schritte. value nennt exakte erwartete Werte oder Texte. "
            "attribute ist nur bei attribute/range gesetzt; url/resize besitzen keinen Selektor. Keine externen Navigationen oder echten Sendungen. "
            "Jede ausgewählte Downloadfunktion benötigt einen download-Schritt mit ihrer Originalkennung unter value. "
            "Dieser Schritt prüft die tatsächliche heruntergeladene Datei und ihren Original-Dateinamen; eine href-Assertion reicht nicht. "
            "Jede ausgewählte Formularfunktion benötigt einen form-Schritt mit ihrer Originalkennung unter value und einem Formularselektor. "
            "Er prüft die Originalfelder, löst die eigene CAPTCHA-Prüfung und leitet die echte Eingabe ausschließlich an den sicheren verify-Dienst. "
            "Dieser liefert die signierte Serverbestätigung ohne eine Nachricht zu speichern oder zu versenden. "
            "Leite Erwartungen ausschließlich aus dem aktuellen Design und Mapping ab; nutze den Code ausschließlich, um Elemente und "
            "Selektoren zu finden. "
            "Erfinde keinen bestandenen Zustand, führe keine Programme aus und ändere keine Dateien."
        ),
        "context": inspection_instructions_context(context, (2,)),
        "target": target,
        "website_files": workspace.snapshot() if snapshot is None else snapshot,
        "available_downloads": downloads,
        "available_forms": forms,
    }
    return prompt, downloads, forms


def prepare_browser_program(context, target, workspace):
    prompt, downloads, forms = browser_program_prompt(context, target, workspace)
    result = assess_inspection(prompt, browser_program_schema(), document_input=True)
    return validate_browser_program(result, target, downloads, forms)


def validate_browser_program(result, target, downloads, forms):
    validate_schema(result, browser_program_schema())
    cases = result["cases"]
    identifiers = [entry["id"] for entry in cases]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Vorschauprüfung enthält doppelte Fallkennungen")
    covered = {item for case in cases for item in case["covers"]}
    if not covered or not covered <= set(target["requirements"]):
        raise ValueError("Vorschauprüfung muss die ausgewählte Stichprobe abdecken")
    for case in cases:
        if len(set(case["widths"])) != len(case["widths"]):
            raise ValueError("Vorschauprüffall enthält doppelte Ansichtsbreiten")
        for step in case["steps"]:
            validate_function_step(step)
        if not any(step["kind"] in assertions for step in case["steps"]):
            raise ValueError("Vorschauprüfung benötigt konkrete überprüfbare Erwartungen")
        if all(step["kind"] == "visible" and step["selector"] in {"body", "html", "*"} for step in case["steps"]):
            raise ValueError("Eine bloß sichtbare Seitenhülle belegt keine Stichprobe")
        if any(step["kind"] not in assertions for step in case["steps"]):
            first = next(index for index, step in enumerate(case["steps"]) if step["kind"] not in assertions)
            last = max(index for index, step in enumerate(case["steps"]) if step["kind"] not in assertions)
            if not any(step["kind"] in assertions for step in case["steps"][:first]) or last == len(case["steps"]) - 1:
                raise ValueError("Vorschauinteraktionen benötigen geprüfte Ausgangs- und Ergebniszustände")
    selected = {identifier.removeprefix("function:") for identifier in covered if identifier.startswith("function:")}
    selected.update(step["value"] for case in cases for step in case["steps"] if step["kind"] in {"download", "form"})
    return bind_browser_forms(
        bind_browser_downloads(result, {key: entry for key, entry in downloads.items() if key in selected}),
        {key: entry for key, entry in forms.items() if key in selected},
    )
