import json
from copy import deepcopy

from app.function_plan_schema import strict_object
from app.website_planning_schema import finding_schema, text
from app.website_project_agents import phase_rule_section

mapping_finding_instructions = phase_rule_section(6, "BEFUNDE")


def mapping_finding_schema(item_ids, page_ids, known):
    fields = finding_schema(classified=True)["properties"]
    fields.update(
        page_id={"type": ["string", "null"], "enum": [*page_ids, None]},
        element_ids={"type": "array", "minItems": 1, "items": {"type": "string", "enum": item_ids}},
        kind={"type": "string", "enum": ["MISSING_EVIDENCE", "CONFLICTING_REQUIREMENTS", "IMPLEMENTATION_NOTE"]},
        source_finding_id={"type": ["string", "null"], "enum": [*[entry["id"] for entry in known], None]} if known else {"type": "null"},
        evidence=text,
        missing_evidence={"type": ["string", "null"], "minLength": 1},
    )
    variants = []
    for kind in fields["kind"]["enum"]:
        variant = deepcopy(fields)
        variant["kind"]["enum"] = [kind]
        variant["missing_evidence"] = text if kind == "MISSING_EVIDENCE" else {"type": "null"}
        if kind == "IMPLEMENTATION_NOTE":
            variant["status"]["enum"] = ["DOCUMENTED"]
            variant["missing_evidence"]["description"] = "Ausführbare Aufgabe für die neue Website, ohne fehlenden Originalnachweis."
        else:
            variant["missing_evidence"]["description"] = (
                "Konkret fehlender Originalinhalt oder nicht ableitbare Entscheidung. "
                "Erst bei der Umsetzung entstehende Angaben sind IMPLEMENTATION_NOTE mit owner IMPLEMENTATION."
            )
        variants.append(strict_object(variant))
    return {"anyOf": variants}


def normalize_mapping_findings(result, items, design):
    originals = {item["id"]: item for item in items}
    known = {finding["id"]: finding for finding in design.get("findings", [])}
    decisions = {entry["id"]: entry for entry in result["elements"]}
    for finding in result["findings"]:
        identifiers = finding["element_ids"]
        if not identifiers or len(set(identifiers)) != len(identifiers) or not set(identifiers) <= originals.keys():
            raise ValueError("Mappingbefund benötigt eindeutige betroffene Katalogkennungen aus seinem eigenen Paket")
        previous = known.get(finding["source_finding_id"])
        if previous and previous.get("status") in {"DOCUMENTED", "RESOLVED"}:
            finding.update({key: previous[key] for key in ("owner", "page_id", "subject", "reason", "next_action")})
            finding.update(status="DOCUMENTED", kind="IMPLEMENTATION_NOTE", missing_evidence=None)
        resolved = all(originals[key]["kind"] == "FINDING" and decisions[key]["original_finding_resolution"] != "UNRESOLVED" for key in identifiers)
        provenance = finding["kind"] == "MISSING_EVIDENCE" and all(
            originals[key]["kind"] in {"ARCHIVED_RESPONSE", "ARCHIVE_INTEGRITY", "RESOURCE"} for key in identifiers
        )
        implementation = finding["owner"] == "IMPLEMENTATION"
        if resolved or provenance or implementation or finding["kind"] == "IMPLEMENTATION_NOTE":
            finding.update(status="DOCUMENTED", kind="IMPLEMENTATION_NOTE", missing_evidence=None)
        if finding["status"] == "OPEN" and finding["kind"] == "MISSING_EVIDENCE" and not finding["missing_evidence"]:
            raise ValueError("Offener Mappingbefund muss den konkret erforderlichen fehlenden Nachweis benennen")
        finding["element_ids"] = sorted(identifiers)
    for key, original in originals.items():
        if original["kind"] != "FINDING" or decisions[key]["original_finding_resolution"] != "UNRESOLVED":
            continue
        if any(finding["status"] == "OPEN" and finding["owner"] == "MAPPING" and key in finding["element_ids"] for finding in result["findings"]):
            continue
        result["findings"].append(
            {
                "owner": "MAPPING",
                "page_id": None,
                "subject": "Ungeklärter Originalbefund",
                "reason": decisions[key]["reason"],
                "next_action": "Den konkret ungeklärten Originalbefund anhand seiner Herkunftsnachweise klären.",
                "element_ids": [key],
                "kind": "MISSING_EVIDENCE",
                "source_finding_id": None,
                "evidence": json.dumps(original["source"], ensure_ascii=False),
                "missing_evidence": decisions[key]["reason"],
                "status": "OPEN",
            }
        )
    return result
