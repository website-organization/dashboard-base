import json

from app.rebuild_dependency_bindings import validate_embedded_record_references
from app.rebuild_hidden_media import hidden_media_candidates
from app.rebuild_panorama_facts import validate_panorama_plan_facts
from app.rebuild_plan_schema import finding_resolutions, rebuild_actions
from app.source_empty_links import omitted_empty_link_indices
from app.source_function_inventory import inventory_digest
from app.source_map_bindings import matches_planned_map
from app.source_panorama_localization import validate_loading_localization_plan

visible_kinds = {"TEXT", "LINK", "MEDIA", "RENDERED_MEDIA", "FORM", "CATALOG_STATE", "PANORAMA", "PANORAMA_SCENE", "EMBEDDED_MAP", "MAP_FEATURE"}
visible_kinds.add("MAP_ASSET")


def plan_text(value, maximum=262144):
    return isinstance(value, str) and 0 < len(value.strip()) <= maximum and "\x00" not in value


def exact_records(values, key, expected, fields, maximum):
    if not isinstance(values, list) or len(values) > maximum:
        raise ValueError("Nachbauplan enthält keine begrenzte vollständige Zuordnung")
    known = {}
    for entry in values:
        if not isinstance(entry, dict) or set(entry) != fields or not plan_text(entry.get(key), 160):
            raise ValueError("Nachbauplan enthält eine unvollständige Entscheidungsposition")
        if entry[key] not in expected or entry[key] in known:
            raise ValueError("Nachbauplan enthält fremde oder doppelte Entscheidungspositionen")
        known[entry[key]] = entry
    if set(known) != set(expected):
        raise ValueError("Nachbauplan lässt erforderliche Entscheidungspositionen aus")
    return known


def validate_plan_action(entry, kind, removable=False):
    if entry["action"] not in rebuild_actions or not all(plan_text(entry[key]) for key in ["reason", "implementation"]):
        raise ValueError("Nachbauplan benötigt eine konkrete Entscheidung mit Begründung und Umsetzung")
    if not isinstance(entry["acceptance"], list) or not 1 <= len(entry["acceptance"]) <= 12 or not all(map(plan_text, entry["acceptance"])):
        raise ValueError("Nachbauplan benötigt konkrete Abnahmekriterien für jede Entscheidung")
    if kind in visible_kinds and entry["action"] in {"OMIT", "SUPPORT_ONLY"} and not (removable and entry["action"] == "OMIT"):
        raise ValueError("Nachbauplan darf ursprüngliche Informationen oder Besucherfunktionen nicht ersatzlos entfernen")


def assess_rebuild_plan_contract(value, context):
    fields = {"page_index", "overview", "layout", "improvements", "groups", "overrides", "capabilities", "findings", "blockers"}
    if not isinstance(value, dict) or set(value) != fields or value["page_index"] != context["page_index"]:
        raise ValueError("Nachbauplan gehört nicht zum vollständigen beauftragten Originalbereich")
    if context["page_index"] is not None and type(value["page_index"]) is not int:
        raise ValueError("Nachbauplan benötigt einen eindeutigen Originalseitenindex")
    if len(json.dumps(value, allow_nan=False).encode()) > 262144 or not all(plan_text(value[key]) for key in ["overview", "layout"]):
        raise ValueError("Nachbauplan überschreitet seinen begrenzten vollständigen Beschreibungsumfang")
    if not isinstance(value["improvements"], list) or not 1 <= len(value["improvements"]) <= 16 or not all(map(plan_text, value["improvements"])):
        raise ValueError("Nachbauplan muss seine konkreten Verbesserungen gegenüber dem Original erklären")
    items = {item["id"]: item for group in context["groups"] for item in group["items"]}
    action_fields = {"action", "reason", "implementation", "acceptance"}
    groups = exact_records(value["groups"], "kind", {group["kind"] for group in context["groups"]}, {"kind", *action_fields}, 64)
    if not isinstance(value["overrides"], list) or len(value["overrides"]) > 1024:
        raise ValueError("Nachbauplan enthält zu viele Einzelabweichungen")
    identifiers = [entry.get("id") for entry in value["overrides"] if isinstance(entry, dict)]
    overrides = exact_records(value["overrides"], "id", identifiers, {"id", *action_fields}, 1024)
    if not set(overrides) <= set(items):
        raise ValueError("Nachbauplan überschreibt eine nicht erfasste Originalposition")
    candidates = context.get("removable_empty_links", [])
    removable = {identifier for candidate in candidates for identifier in candidate["link_positions"]}
    removable.update(
        key
        for key, entry in context.get("website_planning_contract", {}).get("elements", {}).items()
        if entry["treatment"] == "DISCARD" and entry["necessity"] == "UNNECESSARY"
    )
    removable.update(identifier for image in context.get("removable_failed_images", []) for identifier in image["empty_positions"])
    hidden = hidden_media_candidates(context)
    if context.get("hidden_media_candidates", []) != hidden:
        raise ValueError("Verborgene Medien benötigen ihre tatsächlichen gebundenen Originalansichten")
    removable.update(identifier for entry in hidden for identifier in entry["positions"])
    invalid = []
    for item in items.values():
        decision = overrides.get(item["id"], groups[item["kind"]])
        try:
            validate_plan_action(decision, item["kind"], item["id"] in removable and (item["kind"] == "LINK" or item["id"] in overrides))
        except ValueError as error:
            invalid.append(f"{item['id']} ({item['kind']}, {decision.get('action')}): {error}")
    if invalid:
        raise ValueError("Ungültige Originalentscheidungen: " + "; ".join(invalid[:8]))
    omitted_empty_link_indices(candidates, value)
    capabilities = exact_records(
        value["capabilities"],
        "id",
        {entry["id"] for entry in context["capabilities"]},
        {"id", "method", "reason", "implementation", "acceptance"},
        600,
    )
    methods = set(context.get("available_methods", [])) | {"UNRESOLVED", "SUPPORT_ONLY"}
    original_capabilities = {entry["id"]: entry for entry in context["capabilities"]}
    for capability in capabilities.values():
        if not plan_text(capability["method"], 160) or capability["method"] not in methods:
            raise ValueError("Nachbauplan verwendet keine vorhandene Umsetzungsmethode für eine Originalfunktion")
        if not all(plan_text(capability[key]) for key in ["reason", "implementation"]):
            raise ValueError("Nachbauplan benötigt eine konkrete Umsetzung und Begründung für jede Originalfunktion")
        if capability["method"] == "SUPPORT_ONLY" and original_capabilities[capability["id"]]["kind"] != "SCRIPT":
            raise ValueError("Nachbauplan darf eine ursprüngliche Besucherfunktion nicht als bloße Unterstützung auslassen")
        source = original_capabilities[capability["id"]]["source"]
        embedded_methods = {"STATIC_NATIVE", "UNRESOLVED"} if source.get("cyclic_embedding") else {"LOCAL_FRAME_WITH_OWN_VERIFIED_PAGE", "UNRESOLVED"}
        if source.get("embedded_path") and capability["method"] not in embedded_methods:
            raise ValueError("Erfasste Originaleinbettung benötigt ihre eigene vollständig geprüfte Nachbauseite")
        if not matches_planned_map(context, source, capability["method"]):
            raise ValueError("Mehrstandortkarte benötigt ihre eigene tatsächlich verfügbare Übernahmemethode")
        if (
            original_capabilities[capability["id"]]["kind"] == "FORM"
            and source.get("method") == "post"
            and capability["method"] not in {"OWN_FORM_BACKEND", "UNRESOLVED"}
        ):
            raise ValueError("Originales Versandformular benötigt den eigenen freigegebenen Formularserver")
        acceptance = capability["acceptance"]
        if not isinstance(acceptance, list) or not 1 <= len(acceptance) <= 12 or not all(map(plan_text, acceptance)):
            raise ValueError("Originalfunktion benötigt konkrete Abnahmekriterien im Nachbauplan")
    required_findings = {key for key, item in items.items() if item["kind"] == "FINDING"}
    findings = exact_records(value["findings"], "id", required_findings, {"id", "resolution", "reason", "evidence"}, 2048)
    for finding in findings.values():
        evidence = finding["evidence"]
        if finding["resolution"] not in finding_resolutions or not plan_text(finding["reason"]):
            raise ValueError("Originalbefund benötigt eine konkrete vollständige Bewertung")
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= 64 or any(not isinstance(key, str) or key not in items for key in evidence):
            raise ValueError("Originalbefund benötigt tatsächlich erfasste Herkunftsbelege")
    if not isinstance(value["blockers"], list) or len(value["blockers"]) > 1024:
        raise ValueError("Nachbauplan benötigt begrenzte konkrete Hindernisse")
    for blocker in value["blockers"]:
        if not isinstance(blocker, dict) or set(blocker) != {"subject", "reason", "next_action"} or not all(map(plan_text, blocker.values())):
            raise ValueError("Hindernis im Nachbauplan benötigt Grund und nächsten Arbeitsschritt")
    validate_embedded_record_references(value, context)
    validate_panorama_plan_facts(value, context)
    validate_loading_localization_plan(value, context)
    return {"input_sha256": inventory_digest(context), "plan_sha256": inventory_digest(value), "plan": value}


def validate_rebuild_plan(value, context):
    fields = {"page_index", "overview", "layout", "improvements", "groups", "overrides", "capabilities", "findings", "blockers"}
    if not isinstance(value, dict) or set(value) != fields or value["page_index"] != context["page_index"]:
        raise ValueError("Lesbarer Nachbauplan des eigenen Originalbereichs erforderlich")
    if len(json.dumps(value, allow_nan=False).encode()) > 262144:
        raise ValueError("Nachbauplan überschreitet den technischen Übergabeumfang")
    for key in ("groups", "overrides", "capabilities", "findings", "blockers", "improvements"):
        if not isinstance(value[key], list):
            raise ValueError("Nachbauplan benötigt strukturierte Listen: " + key)
    return {"input_sha256": inventory_digest(context), "plan_sha256": inventory_digest(value), "plan": value}
