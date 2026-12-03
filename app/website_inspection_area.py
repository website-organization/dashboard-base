from uuid import uuid4

from app.website_inspection_materials import inspection_sample_materials
from app.website_inspection_prompts import category_instructions
from app.website_inspection_sampling import assess_inspection
from app.website_inspection_stages import (
    category_schema,
    classified_findings,
    complete_inspection_result,
    create_inspection_plan,
)
from app.website_instruction_inspection import instruction_inspection_schema, instruction_targets
from app.website_planning_validation import validate_schema

inspection_instructions = (
    "Prüfe ausschließlich den angegebenen Teilbereich der aktuellen Schleife anhand ihrer aktuellen Phasenergebnisse. "
    "Prüfe ausschließlich die ausgewiesene Stichprobe; wiederhole keine vollständigen Katalog- oder Zuordnungsprüfungen. "
    "Im Bereich Erfassung gehe von den unabhängigen Originalbildern, Browserbeobachtungen und Originaldokumenten aus. "
    "Suche darin gezielt Inhalte oder Bedienzustände, die in captured_pages fehlen oder falsch erfasst wurden. "
    "Kontrolliere nicht Position für Position den gesamten erfassten Bestand. Design, Mapping und Website-Code gehören nicht in diesen Bereich. "
    "Im Bereich Mapping bewerte ausschließlich die ausgewählten original_positions und mapping_decisions gegen den Designplan: "
    "Sind Zuordnung, Zusammenführung, Verbesserung oder begründetes Weglassen fachlich sinnvoll? Prüfe keine Umsetzung und keine Erfassung erneut. "
    "Ab Schleife 2 prüfe ausschließlich, ob die an die jeweiligen Phasen gerichteten Anweisungen korrekt umgesetzt wurden. "
    "Bewerte jede Position aus required_instruction_checks einzeln unter instruction_checks und dokumentiere ihren aktuellen Nachweis. "
    "Verwende keine zusätzlichen Ergebnisse früherer Schleifen. Die aktuellen Phasenergebnisse enthalten ihre verwendeten Anweisungen. "
    "Übernimm alle notierten Probleme. Ein übernommenes Problem darf nur mit einem konkreten aktuellen Nachweis als behoben gelten. "
    "documented_original_failures enthält dokumentierte Originalfehler, erkannte Funktionen und allgemeine Erfassungsgrenzen. "
    "ORIGINAL_RESOURCE_UNAVAILABLE dokumentiert einen Originalabruf mit HTTP 404 oder 410, keine Erfassungslücke. "
    "Erhalte den Verweis und Abrufnachweis; erfinde keinen Inhalt und verlange keinen erfolgreichen Originalabruf. "
    "CAPTURE_LIMITATION beschreibt eine allgemeine Grenze des Archivs, allein keine konkret fehlende Erfassung. "
    "Prüfe konkrete Daten- und Interaktionslücken unabhängig davon anhand der aktuellen Nachweise. "
    "Andere dokumentierte Planungshinweise bleiben mit Belegen und Zuständigkeit erhalten; allein daraus folgt kein Prüfungsfehler. "
    "Sie bleiben dokumentiert und sind allein kein Erfassungsfehler. Verlange weder eine Reparatur der Originalwebsite noch "
    "ihre erfolgreiche Ausführung. Prüfe stattdessen die erkannte Funktion, ihr beabsichtigtes Verhalten und ihre vollständige Weitergabe. "
    "Verlange auch keinen gesonderten Nachweis eines Originaldefekts oder seiner Ursache. Andere Lücken sind getrennt zu bewerten. "
    "Fehlende Funktionsübernahme oder unklare Absicht bleiben eigenständige offene Befunde. resolutions bewertet nur inherited. "
    "reconciled_capture_findings sind durch erneuten Abgleich mit den gesicherten Browseransichten und dem endgültigen "
    "Erfassungsbestand bereits erledigte Erfassungslücken. Erhalte ihre Nachweise; werte sie nicht erneut allein als fehlende Erfassung. "
    "Dokumentiere konkrete Befunde, Belege und das erwartete Ergebnis. Benenne die geprüften Positionen und Grenzen der Stichprobe. "
    "Bestanden bedeutet ausschließlich: In der geprüften Stichprobe wurden keine offenen Probleme gefunden. "
    "Bei einer Auffälligkeit untersuche die vorhandenen Nachweise ihres unmittelbaren Umfelds gezielt genauer, ohne andere Bereiche neu zu prüfen. "
    "Ändere keine Dateien, Anforderungen oder Pläne."
)


def inspect_current_area(context, area, label, inherited, build_id):
    originals = inherited
    documented = [finding for finding in inherited if finding.get("status") == "DOCUMENTED"]
    reconciled = [finding for finding in inherited if finding.get("status") == "RESOLVED" and finding.get("classification") == "CAPTURE_RECONCILED"]
    inherited = [finding for finding in inherited if finding not in documented and finding not in reconciled]
    materials, images = inspection_sample_materials(context, area, build_id)
    elements, references = create_inspection_plan(materials, images, originals)
    materials, images = inspection_sample_materials(context, area, build_id, references)
    targets = instruction_targets(materials, area)
    schema = category_schema(instruction_inspection_schema(targets), elements)
    candidate = assess_inspection(
        {
            "inspection_stage": "CHECK",
            "instructions": inspection_instructions + category_instructions,
            "area": label,
            "context": materials,
            "elements": elements,
            "inherited": inherited,
            "documented_original_failures": documented,
            "reconciled_capture_findings": reconciled,
            "required_instruction_checks": targets,
            "required_image_inspection": bool(images),
        },
        schema,
        document_input=True,
        image_documents=images,
    )
    validate_schema(candidate, schema)
    resolutions = {entry["id"]: entry for entry in candidate["resolutions"]}
    if set(resolutions) != {finding["id"] for finding in inherited}:
        raise ValueError("Prüfung muss jedes übernommene Problem nachvollziehbar bewerten")
    findings = [{**entry, "element_ids": [entry["id"]]} for entry in [*documented, *reconciled]]
    findings.extend(classified_findings(inherited, resolutions))
    findings.extend({"id": uuid4().hex, "status": "OPEN", **finding} for finding in candidate["findings"])
    result = {
        "status": "FAILED" if any(entry["status"] == "OPEN" for entry in findings) else "PASSED",
        "findings": findings,
        "evidence": "Stichprobenprüfung: " + candidate["evidence"],
        "instruction_checks": candidate.get("instruction_checks", {}),
        "sample": materials["sample"],
    }
    return complete_inspection_result(result, elements, candidate)
