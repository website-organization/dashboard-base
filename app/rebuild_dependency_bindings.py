import re

record_reference = re.compile(r"\b(?:verified_plan_)?record_sha256[\s:'`\"=]+([a-f\d]{64})\b", re.IGNORECASE | re.ASCII)


def dependency_binding_instructions(context):
    if not context.get("verified_dependency_plans"):
        return ""
    return (
        " Datensatzbindungen gelten in allen Entscheidungsbereichen einschließlich groups, overrides und capabilities. "
        "Verweise bevorzugt nur per bestätigtem Seitenpfad. Falls du record_sha256 im Freitext nennst, muss der Wert die "
        "tatsächliche Datensatzprüfsumme dieses bestätigten Teilplans sein; input_sha256 und coverage_sha256 sind keine Ersatzwerte. "
    )


def validate_embedded_record_references(plan, context):
    children = {entry["path"]: entry["record_sha256"] for entry in context.get("verified_dependency_plans", [])}
    if not children:
        return
    for entry in [*plan.get("groups", []), *plan.get("overrides", [])]:
        text = "\n".join([entry["reason"], entry["implementation"], *entry["acceptance"]])
        paths = [path for path in children if path in text]
        allowed = {children[path] for path in paths} if paths else set(children.values())
        if any(digest.lower() not in allowed for digest in record_reference.findall(text)):
            raise ValueError("Entscheidungsbereich verweist auf eine falsche Datensatzprüfsumme. Verwende den Pfad des bestätigten Teilplans.")
    paths = {entry["id"]: entry["source"].get("embedded_path") for entry in context["capabilities"]}
    for capability in plan["capabilities"]:
        path = paths[capability["id"]]
        if path not in children:
            continue
        text = "\n".join([capability["reason"], capability["implementation"], *capability["acceptance"]])
        if any(digest.lower() != children[path] for digest in record_reference.findall(text)):
            raise ValueError(f"Einbettung {path} verweist auf eine falsche Datensatzprüfsumme. Verwende den Pfad des bestätigten Teilplans.")
