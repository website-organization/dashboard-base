import json

from app.agent_assessment import maximum_assessment_bytes

position_instructions = (
    " Für die Antwort besitzt jede Originalposition einen nullbasierten position_index. "
    "Verwende ausschließlich in overrides[].id, findings[].id und findings[].evidence[] den expliziten position_index als Ganzzahl. "
    "Vor der vollständigen Prüfung wird jeder Index wieder in seine eigene Originalkennung aufgelöst. "
    "In allen weiteren Feldern gelten weiterhin die Originalkennungen. Erhalte alle Entscheidungen, Begründungen und Nachweise."
)


def index_proposal_positions(prompt, schema):
    original = prompt["original"]
    groups = original["groups"]
    finding_ids = [item["id"] for group in groups if group["kind"] == "FINDING" for item in group["items"]]
    if sum(map(len, finding_ids)) < 2048:
        return prompt, ()
    identifiers = [item["id"] for group in groups for item in group["items"]]
    indices = {identifier: index for index, identifier in enumerate(identifiers)}
    if len(indices) != len(identifiers):
        raise ValueError("Positionsverweise benötigen eindeutige Originalkennungen im eigenen Planungsbereich")
    numbered = [{**group, "items": [{**item, "position_index": indices[item["id"]]} for item in group["items"]]} for group in groups]
    request = {**prompt, "original": {**original, "groups": numbered}, "instructions": prompt["instructions"] + position_instructions}
    if len(json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()) > maximum_assessment_bytes:
        return prompt, ()
    position = {"type": "integer", "minimum": 0, "maximum": len(identifiers) - 1}
    fields = schema["properties"]
    fields["overrides"]["items"]["properties"]["id"] = position
    findings = fields["findings"]["items"]["properties"]
    allowed = findings["id"].get("enum")
    findings["id"] = {**position, "enum": [indices[identifier] for identifier in allowed]} if allowed else position
    findings["evidence"]["items"] = position
    return request, identifiers


def expand_proposal_positions(response, identifiers):
    def original_id(index):
        if type(index) is not int or not 0 <= index < len(identifiers):
            raise ValueError(f"Originalpositionsindex muss eine Ganzzahl von 0 bis {len(identifiers) - 1} sein")
        return identifiers[index]

    if not isinstance(response, dict) or any(not isinstance(response.get(key), list) for key in ("overrides", "findings")):
        raise ValueError("Nachbauvorschlag benötigt die vollständigen Listen seiner Einzelentscheidungen und Originalbefunde")
    if any(not isinstance(entry, dict) for key in ("overrides", "findings") for entry in response[key]):
        raise ValueError("Positionszuordnung benötigt vollständige Entscheidungsobjekte")
    if any(not isinstance(entry.get("evidence"), list) for entry in response["findings"]):
        raise ValueError("Jeder Originalbefund benötigt eine Liste konkreter Herkunftspositionen")
    overrides = [{**entry, "id": original_id(entry.get("id"))} for entry in response["overrides"]]
    findings = []
    for entry in response["findings"]:
        evidence = [original_id(index) for index in entry["evidence"]]
        findings.append({**entry, "id": original_id(entry.get("id")), "evidence": evidence})
    return {**response, "overrides": overrides, "findings": findings}
