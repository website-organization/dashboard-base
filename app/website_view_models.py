from app.agent_assessment import assess_source_functions
from app.assessment_context import phase_assessments
from app.function_plan_schema import strict_object
from app.website_planning_validation import validate_schema
from app.website_project_agents import phase_rule_section


def view_assessment(section, data, field, output, *, effort, images=(), observe=None):
    prompt = {"instructions": phase_rule_section(4, section), **data}
    schema = strict_object({field: output})
    model = "gpt-6-luna"
    observers = (
        {
            "request_observer": lambda raw: observe(request=raw, schema=schema, model=model, reasoning_effort=effort),
            "response_observer": lambda raw: observe(output=raw),
        }
        if observe
        else {}
    )
    with phase_assessments(None):
        answer = assess_source_functions(
            prompt, schema, images, model=model, reasoning_effort=effort, app_server=True, attach_image_collection=True, **observers
        )
    return validate_schema(answer, schema)[field]


def select_view_pages(context, observe=None):
    pages = context["results"].get("5", {}).get("data", {}).get("design", {}).get("pages", [])
    if not pages:
        raise ValueError("Keine Zielseiten zur Vorschauprüfung vorhanden")
    count = min(5, len(pages))
    titles = [{"number": index, "title": page["title"]} for index, page in enumerate(pages, 1)]
    numbers = view_assessment(
        "ANSICHT_AUSWAHL",
        {"pages": titles},
        "numbers",
        {"type": "array", "minItems": count, "maxItems": count, "items": {"type": "integer", "minimum": 1, "maximum": len(pages)}},
        effort="high",
        observe=observe,
    )
    if len(set(numbers)) != count:
        raise ValueError("Die Seitenauswahl enthält doppelte Nummern")
    return [{key: pages[number - 1][key] for key in ("id", "path", "title")} for number in numbers]


def evaluate_view(browser, images):
    events = []
    for event in browser["events"]:
        observation = {key: event[key] for key in ("message", "top", "height")}
        if "image" in event:
            observation["image"] = event["image"]["index"]
        events.append(observation)
    observations = {key: browser[key] for key in ("path", "width", "stop", "diagnostics")}
    return view_assessment(
        "ANSICHT_AUSWERTUNG",
        {**observations, "events": events},
        "text",
        {"type": "string"},
        effort="medium",
        images=images,
    ).strip()


def summarize_views(pages):
    texts = [{"page": page["title"], "width": view["width"], "text": view["luna"]["text"]} for page in pages for view in page["views"]]
    return view_assessment(
        "ANSICHT_ERGEBNIS", {"views": texts}, "verdict", {"type": "string", "enum": ["Alles passt", "Fehler gefunden"]}, effort="high"
    )
