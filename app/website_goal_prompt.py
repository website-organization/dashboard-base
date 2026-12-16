import json
from copy import deepcopy

from app.original_download_archive import unavailable_original_downloads
from app.rebuild_form_materials import planning_form_materials
from app.website_goal_downloads import implementation_download_materials
from app.website_goal_tools import maximum_implementation_input_characters
from app.website_phase_model_data import phase_model_data
from app.website_planning_state import require_stage
from app.website_project_agents import project_agent_instructions


def implementation_inputs(progress, source, page, customer_form):
    mapping = require_stage(progress, "MAPPING")
    own = deepcopy(mapping)
    elements = mapping.get("elements", {})
    entries = elements.values() if isinstance(elements, dict) else elements
    selected = [entry for entry in entries if any(place["page_id"] == page["id"] for place in entry.get("placements", []))]
    own["elements"] = selected
    replaced = {entry["original_path"] for entry in progress.state.get("prepared_media_bindings", []) if entry.get("status") != "ORIGINAL"}
    return phase_model_data(
        {
            "design": require_stage(progress, "DESIGN"),
            "mapping": own,
            "original_website": source,
            "media_plan": [entry for entry in progress.state.get("media_plan", []) if entry["path"] not in replaced],
            "prepared_media_bindings": progress.state.get("prepared_media_bindings", []),
            "media_library": [entry for entry in progress.state.get("media_library", []) if entry["path"] not in replaced],
            "source_downloads": implementation_download_materials(source, progress.state.get("source_downloads", [])),
            "unavailable_downloads": list(unavailable_original_downloads(progress.state).values()),
            "form_materials": {**planning_form_materials(progress.state), "customer_form": customer_form},
            "context": {key: progress.context[key] for key in ("round", "phase", "instructions")},
        }
    )


def implementation_goal_prompt(progress, workspace, page, inputs):
    entry = "src/pages/" + page["id"] + "/main.tsx"
    objective = (
        f"Setze die Zielseite {page['title']} unter {page['path']} vollständig mit React/TSX um. "
        "Medien mit Status ORIGINAL unverändert verwenden, UNAVAILABLE dokumentiert auslassen. Keine Medienfreigabe nachfordern. "
        "Behebe dabei alle vom Schreibzugriff und validate_implementation gemeldeten Fehler, "
        "bis die aktuelle Seite erfolgreich gespeichert und validiert ist. "
        "Bildinhalte mit inspect_website_image über den Runner lesen, nicht mit view_image. "
        "Fehlende lokale Wunschschriften bei erlaubtem Systemschrift-Fallback dokumentieren und den Fallback verwenden; kein blocked allein deshalb. "
        "Dokumentierte IMPLEMENTATION_NOTE-Aufgaben aus dem Mapping einschließlich ihrer Folgeanpassungen umsetzen. "
        "DOCUMENTED beschreibt ihre Übergabe und bedeutet nicht, dass die Aufgabe schon erledigt ist. "
        "Eine fehlende Formular-Backendanbindung als Befund dokumentieren. Vorhandene form_materials integrieren. "
        "Nach erfolgreicher Seitenvalidierung das Goal als complete abschließen; "
        "fehlende Versandkonfiguration oder nicht nachgewiesene Zustellung allein begründen kein blocked."
    )
    instructions = (
        project_agent_instructions(workspace)
        + "\n"
        + objective
        + "\nread_implementation_input liefert eine JSON-Hülle mit content, characters, next_offset und has_more. "
        + f"Lies pro Aufruf höchstens {maximum_implementation_input_characters} Zeichen. Sammle content mit offset=next_offset bis has_more=false. "
        + "Parse erst den vollständig zusammengesetzten Inhalt als JSON; eine Fehlerantwort ist kein Eingabedokument.\n"
        + json.dumps({"target_page": page, "entry": entry, "inputs": list(inputs)}, ensure_ascii=False)
    )
    return objective, instructions
