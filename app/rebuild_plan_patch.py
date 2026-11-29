import json
import re
from copy import deepcopy

from app.function_plan_schema import strict_object

editable_fields = {"overview", "layout", "improvements", "groups", "overrides", "capabilities", "findings", "blockers"}


def revision_schema():
    text = {"type": "string"}
    change = strict_object({"operation": {"type": "string", "enum": ["add", "replace", "remove"]}, "path": text, "value_json": text})
    return strict_object(
        {
            "reason": text,
            "changes": {"type": "array", "maxItems": 128, "items": change},
        }
    )


def patch_plan(previous, response):
    if not isinstance(response, dict) or set(response) != {"reason", "changes"} or not isinstance(response["reason"], str):
        raise ValueError("Planüberarbeitung benötigt Begründung und gezielte Änderungen")
    changes = response["changes"]
    if not isinstance(changes, list) or len(changes) > 128:
        raise ValueError("Planüberarbeitung überschreitet den begrenzten Änderungsumfang")
    result = deepcopy(previous)
    for change in changes:
        if not isinstance(change, dict) or set(change) != {"operation", "path", "value_json"}:
            raise ValueError("Planänderung besitzt kein eindeutiges Format")
        operation, path = change["operation"], change["path"]
        if operation not in {"add", "replace", "remove"} or not isinstance(path, str) or not path.startswith("/"):
            raise ValueError("Planänderung benötigt eine erlaubte Operation und einen absoluten Feldpfad")
        if re.search(r"~(?![01])", path):
            raise ValueError("Planänderung verwendet ungültige Feldmaskierung")
        parts = [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]
        if parts[0] not in editable_fields or len(parts) == 1 and parts[0] not in {"overview", "layout"}:
            raise ValueError("Vollständige Planlisten dürfen nicht ersetzt werden; einzelne Einträge gezielt ändern")
        target = result
        for part in parts[:-1]:
            target = target[array_index(part, len(target))] if isinstance(target, list) else target[part]
        key = parts[-1]
        value = json.loads(change["value_json"]) if operation != "remove" else None
        if isinstance(target, list):
            index = len(target) if key == "-" and operation == "add" else array_index(key, len(target), operation == "add")
            if operation == "add":
                target.insert(index, value)
            elif operation == "remove":
                target.pop(index)
            else:
                target[index] = value
        elif isinstance(target, dict):
            if operation != "add" and key not in target:
                raise ValueError("Planänderung verweist auf ein nicht vorhandenes Feld")
            if operation == "remove":
                target.pop(key)
            else:
                target[key] = value
        else:
            raise ValueError("Planänderung verweist nicht auf ein strukturiertes Feld")
    if set(result) != set(previous) or result.get("page_index") != previous.get("page_index"):
        raise ValueError("Planüberarbeitung darf weder die Planstruktur noch die Seitenzuordnung entfernen")
    return result


def array_index(value, length, insertion=False):
    if not re.fullmatch(r"0|[1-9][0-9]*", value):
        raise ValueError("Planänderung benötigt einen gültigen Listenindex")
    index = int(value)
    if index >= length + int(insertion):
        raise ValueError("Planänderung verweist außerhalb der vorhandenen Liste")
    return index
