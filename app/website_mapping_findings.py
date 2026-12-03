import json
from copy import deepcopy

from app.function_plan_schema import strict_object
from app.website_planning_schema import finding_schema, text

mapping_finding_instructions = (
    " Prüfe ausschließlich original_elements dieses Pakets. Andere Katalogpositionen werden getrennt bearbeitet; "
    "ihr Fehlen im Paket ist keine Erfassungs- oder Mappinglücke. Der vollständige Designplan ist verbindlich, "
    "einschließlich seiner dokumentierten Originalfehler, erledigten Abgleiche und bereits festgelegten Lösungen. "
    "Setze diese Vorgaben in deinen Zuordnungen um, statt sie erneut als offene Befunde zu melden. "
    "mapping_evidence enthält ausschließlich gebundene Nachweise zur jeweiligen Originalposition; getrennte Text- und "
    "Linkpositionen sind keine fehlenden Informationen. Beurteile Skripte anhand des beigefügten gesicherten Inhalts. "
    "findings bleibt leer, wenn alle Entscheidungen anhand von Design und Positionsnachweisen möglich sind. "
    "Ein neuer Befund benötigt die betroffenen element_ids dieses Pakets sowie einen konkreten evidence-Nachweis. "
    "OPEN ist nur bei einer tatsächlich ungeklärten Entscheidung zulässig: Benenne bei MISSING_EVIDENCE unter "
    "missing_evidence den konkret erforderlichen, in den Positionsnachweisen und im Design fehlenden Beleg. "
    "CONFLICTING_REQUIREMENTS bezeichnet einen konkreten unaufgelösten Widerspruch. Allgemeine Archivgrenzen, "
    "bekannte Originaldefekte und bloße Umsetzungsvorgaben sind höchstens DOCUMENTED/IMPLEMENTATION_NOTE. "
    "Falls du einen vorhandenen Designbefund erwähnst, referenziere seine id unter source_finding_id und erhalte "
    "dessen dokumentierten oder erledigten Status. Formuliere denselben Befund nicht als neue Lücke um. "
    "Anforderungen an spätere Phasen erhalten deren owner; sie sind keine offenen Mappingfehler."
    " ARCHIVED_RESPONSE, ARCHIVE_INTEGRITY und RESOURCE dokumentieren Herkunft und Sicherung. Entscheide dort nur "
    "über diesen technischen Nachweis; fordere keine erneute visuelle oder funktionale Bewertung des eigentlichen "
    "Mediums. Seine Besucherfunktion wird an der eigenen MEDIA-, Steuerungs- oder Funktionsposition zugeordnet."
)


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
        if resolved or provenance or finding["kind"] == "IMPLEMENTATION_NOTE":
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
