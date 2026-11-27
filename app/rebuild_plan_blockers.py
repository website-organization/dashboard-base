from app.rebuild_model_markings import model_identification_blockers


def incomplete_plan_endings(plan):
    findings = []

    def inspect(value, path):
        if isinstance(value, dict):
            for key, item in value.items():
                inspect(item, f"{path}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                inspect(item, f"{path}[{index}]")
        elif isinstance(value, str) and (value.rstrip().endswith("\u00ad") or len(value) == 1600 and not value.endswith(tuple(".!?。！？…"))):
            findings.append(
                {
                    "subject": path,
                    "reason": f"Vollständiger Abschluss der Planangabe am Textende nicht belegt: {value[-90:]}",
                    "next_action": "Den Gedanken anhand der Originalbelege vervollständigen. Fachbegriffe, Pfade und Code vollständig erhalten.",
                }
            )

    inspect(plan, "plan")
    return findings


def rebuild_scope_blockers(record, context):
    plan = record["plan"]
    blockers = [*plan["blockers"], *model_identification_blockers(plan, context)]
    groups = {entry["kind"]: entry for entry in plan["groups"]}
    overrides = {entry["id"]: entry for entry in plan["overrides"]}
    unresolved = []
    for group in context["groups"]:
        for item in group["items"]:
            decision = overrides.get(item["id"], groups[group["kind"]])
            if decision["action"] == "UNRESOLVED":
                unresolved.append((item["id"], decision["reason"]))
    unresolved.extend((entry["id"], entry["reason"]) for entry in plan["capabilities"] if entry["method"] == "UNRESOLVED")
    unresolved.extend((entry["id"], entry["reason"]) for entry in plan["findings"] if entry["resolution"] == "UNRESOLVED")
    blockers.extend(
        {"subject": key, "reason": reason, "next_action": "Originalzustand und gleichwertige Umsetzung mit konkretem Nachweis klären."}
        for key, reason in unresolved
    )
    if context["missing_source_information"]:
        blockers.append(
            {
                "subject": "missing_original_information",
                "reason": "Referenzierte Originalzustände wurden noch nicht vollständig gesichert.",
                "next_action": "Die im Originalbestand benannten fehlenden Dokumente, Karten oder Katalogzustände vollständig erfassen.",
            }
        )
    return list({(value["subject"], value["reason"]): value for value in blockers}.values())
