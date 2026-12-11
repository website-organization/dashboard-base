from copy import deepcopy
from uuid import uuid4

from app.website_inspection_stages import classified_findings, prepare_inspection_result, summarize_inspection_result
from app.website_inspection_trace import assess_inspection
from app.website_planning_validation import validate_schema


def evaluation_findings(base, inherited, candidate):
    resolutions = {entry["id"]: entry for entry in candidate["resolutions"]}
    if len(resolutions) != len(candidate["resolutions"]) or set(resolutions) != {entry["id"] for entry in inherited}:
        raise ValueError("Jeder übernommene Hinweis benötigt genau eine Einordnung unter resolutions")
    return [
        *deepcopy(base.get("findings", [])),
        *classified_findings(inherited, resolutions),
        *[{"id": uuid4().hex, "status": "OPEN", **entry} for entry in candidate["findings"]],
    ]


def include_browser_findings(findings, required, candidate):
    confirmed = {identifier for entry in required for identifier in entry["element_ids"]}
    if not confirmed:
        return candidate
    covered = {identifier for entry in findings if entry.get("status") == "OPEN" for identifier in entry["element_ids"]}
    additions = []
    for entry in required:
        missing = [identifier for identifier in entry["element_ids"] if identifier not in covered]
        if missing:
            additions.append({**entry, "element_ids": missing})
            covered.update(missing)
    findings.extend(additions)
    reviewed = candidate["reviewed_element_ids"]
    candidate = {
        **candidate,
        "findings": [*candidate["findings"], *additions],
        "reviewed_element_ids": [*reviewed, *sorted(confirmed - set(reviewed))],
    }
    for category in ("interesting", "notes"):
        candidate[category] = [
            {**entry, "element_ids": remaining}
            for entry in candidate[category]
            if (remaining := [identifier for identifier in entry["element_ids"] if identifier not in confirmed])
        ]
    return candidate


def retain_partial_evaluation(base, elements, inherited, required, candidate, error):
    untested = set(base.get("not_checked_element_ids", []))
    findings = [{"id": uuid4().hex, "status": "OPEN", **entry} for entry in candidate["findings"] if not untested.intersection(entry["element_ids"])]
    covered = {identifier for entry in findings for identifier in entry["element_ids"]}
    findings.extend(deepcopy(entry) for entry in required if not set(entry["element_ids"]) <= covered)
    return {
        **deepcopy(base),
        "status": "FAILED" if findings else "BLOCKED",
        "findings": findings,
        "errors": findings,
        "checked_elements": elements,
        "interesting": candidate["interesting"],
        "notes": candidate["notes"],
        "categories_ready": True,
        "evaluation_incomplete": True,
        "inherited_phase_errors": [*base.get("inherited_phase_errors", []), *base.get("findings", []), *inherited],
        "execution_errors": [*base.get("execution_errors", []), {"problem": "Auswertung nicht vollständig zuordenbar", "evidence": str(error)}],
    }


def assess_classified_inspection(prompt, schema, base, elements, inherited, required=(), **options):
    for attempt in range(3):
        candidate = assess_inspection(prompt, schema, **options)
        schema_valid = False
        try:
            validate_schema(candidate, schema)
            schema_valid = True
            untested = set(base.get("not_checked_element_ids", []))
            if any(untested.intersection(entry["element_ids"]) for entry in candidate["findings"]):
                raise ValueError("Nicht auswertbare Prüffälle sind keine belegten Websitefehler; ordne sie mit ihrer Einschränkung unter notes ein")
            findings = evaluation_findings(base, inherited, candidate)
            candidate = include_browser_findings(findings, required, candidate)
            result = {
                **deepcopy(base),
                "findings": findings,
                "evidence": candidate["evidence"],
                "instruction_checks": candidate.get("instruction_checks", {}),
            }
            result = prepare_inspection_result(result, elements, candidate)
        except ValueError as error:
            if attempt == 2:
                if not schema_valid:
                    raise
                return summarize_inspection_result(retain_partial_evaluation(base, elements, inherited, required, candidate, error))
            prompt = {
                **prompt,
                "previous_response": candidate,
                "validation_error": str(error),
                "repair_instructions": "Korrigiere ausschließlich die Einordnung der unveränderten Prüfliste. "
                "Erhalte belegte Fehler und Nachweise. Übernommene Hinweise benötigen resolutions, keine zusätzliche Browserprüfung. "
                "Führe keine neue Prüfung durch. Liefere die vollständige korrigierte Antwort.",
            }
        else:
            return summarize_inspection_result(result)
