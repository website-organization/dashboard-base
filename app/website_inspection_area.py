from uuid import uuid4

from app.agent_assessment import assess_source_functions
from app.website_inspection_rules import inspection_rule_findings
from app.website_instruction_inspection import instruction_findings, instruction_inspection_schema, instruction_targets
from app.website_planning_validation import validate_schema

inspection_instructions = (
    "Prüfe ausschließlich den angegebenen Teilbereich der aktuellen Schleife anhand ihrer aktuellen Phasenergebnisse. "
    "In Schleife 1 prüfe Vollständigkeit und korrekte Übernahme entlang Erfassung, Mapping, Seitenplänen und Gesamtplan. "
    "Ab Schleife 2 prüfe ausschließlich, ob die an die jeweiligen Phasen gerichteten Anweisungen korrekt umgesetzt wurden. "
    "Bewerte jede Position aus required_instruction_checks einzeln unter instruction_checks und dokumentiere ihren aktuellen Nachweis. "
    "Verwende keine zusätzlichen Ergebnisse früherer Schleifen. Die aktuellen Phasenergebnisse enthalten ihre verwendeten Anweisungen. "
    "Übernimm alle notierten Probleme. Ein übernommenes Problem darf nur mit einem konkreten aktuellen Nachweis als behoben gelten. "
    "Dokumentiere konkrete Befunde, Belege und das erwartete Ergebnis. Behaupte keine vollständige Prüfung ohne ausreichende Belege. "
    "Ändere keine Dateien, Anforderungen oder Pläne."
)


def inspect_current_area(context, area, label, inherited):
    rules = inspection_rule_findings(area, context)
    targets = instruction_targets(context, area)
    schema = instruction_inspection_schema(targets)
    candidate = assess_source_functions(
        {
            "instructions": inspection_instructions,
            "area": label,
            "context": context,
            "inherited": inherited,
            "rule_findings": rules,
            "required_instruction_checks": targets,
        },
        schema,
        document_input=True,
    )
    validate_schema(candidate, schema)
    resolutions = {entry["id"]: entry for entry in candidate["resolutions"]}
    if set(resolutions) != {finding["id"] for finding in inherited}:
        raise ValueError("Prüfung muss jedes übernommene Problem nachvollziehbar bewerten")
    findings = [
        {
            **finding,
            "status": "RESOLVED" if resolutions[finding["id"]]["resolved"] else "OPEN",
            "resolution_evidence": resolutions[finding["id"]]["evidence"],
        }
        for finding in inherited
    ]
    findings.extend({"id": uuid4().hex, "status": "OPEN", **finding} for finding in candidate["findings"])
    findings.extend(instruction_findings(candidate, targets))
    findings.extend({"id": uuid4().hex, "status": "OPEN", "problem": message, "evidence": message} for message in rules)
    if candidate["status"] == "FAILED" and not any(finding["status"] == "OPEN" for finding in findings):
        findings.append({"id": uuid4().hex, "status": "OPEN", "problem": candidate["evidence"], "evidence": candidate["evidence"]})
    passed = candidate["status"] == "PASSED" and not any(finding["status"] == "OPEN" for finding in findings)
    return {
        "status": "PASSED" if passed else "FAILED",
        "findings": findings,
        "evidence": candidate["evidence"],
        "instruction_checks": candidate.get("instruction_checks", {}),
    }
