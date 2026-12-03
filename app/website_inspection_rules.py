from app.source_function_inventory import source_function_inventory


def phase_data(context, phase):
    return context["results"].get(str(phase), {}).get("data", {})


def inspection_rule_findings(area, context):
    if context["round"] > 1:
        return []
    capture = phase_data(context, 0)
    mapping = phase_data(context, 6).get("mapping", {})
    failures = []
    if area == "capture":
        source = capture.get("source", {})
        if not source.get("pages"):
            failures.append("Die Erfassung enthält keine Originalseiten.")
        elif not source_function_inventory(source)["capture_complete"]:
            failures.append("Der aktuelle Erfassungsbestand enthält nicht vollständig erfasste Funktionen oder Bedienzustände.")
    elif area == "mapping":
        if not mapping.get("pages"):
            failures.append("Das Mapping enthält keine abgeschlossenen Zielseiten.")
        inventory = capture.get("functions")
        if inventory is None:
            if not capture.get("source", {}).get("pages"):
                return failures + ["Der Funktionsbestand der Erfassung fehlt als Grundlage für die Mappingprüfung."]
            inventory = [function for page in source_function_inventory(capture["source"])["pages"] for function in page["capabilities"]]
        expected = {function["id"] for function in inventory}
        mapped = {function["id"] for page in mapping.get("pages", []) for function in page.get("functions", [])}
        dispositions = mapping.get("function_dispositions", {})
        omitted = {
            identifier
            for identifier, decision in dispositions.items()
            if decision.get("decision") in {"UNNECESSARY", "SUPPORT_ONLY"} and str(decision.get("reason", "")).strip()
        }
        failures.extend(
            "Erfasste Funktion weder zugeordnet noch begründet weggelassen: " + identifier for identifier in sorted(expected - mapped - omitted)
        )
        failures.extend(
            "Ungeklärter Verbleib der Funktion: " + identifier for identifier, entry in dispositions.items() if entry.get("decision") == "UNRESOLVED"
        )
    elif area == "overall_plan":
        design = phase_data(context, 5).get("design", {})
        expected = {page["id"] for page in design.get("pages", [])}
        actual = {page["id"] for page in mapping.get("pages", [])}
        if not expected:
            failures.append("Der vollständige Designplan mit Zielseiten fehlt.")
        failures.extend("Designziel fehlt im Mapping: " + identifier for identifier in sorted(expected - actual))
        failures.extend("Mapping enthält eine nicht im Design vorgesehene Seite: " + identifier for identifier in sorted(actual - expected))
    return failures
