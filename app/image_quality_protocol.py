from app.agent_errors import CodexExecutionError

decisions = {"KEEP", "RESTORE", "NATIVE_SIZE", "AUTHENTIC_REQUIRED", "REBUILD"}
kinds = {"PORTRAIT", "PHOTO", "BANNER", "TECHNICAL", "ICON", "OTHER"}


def quality_schema(digests):
    allowed = [
        (["TECHNICAL"], ["KEEP", "NATIVE_SIZE", "AUTHENTIC_REQUIRED", "REBUILD"]),
        (["ICON"], ["KEEP", "NATIVE_SIZE", "AUTHENTIC_REQUIRED"]),
        (sorted(kinds - {"TECHNICAL", "ICON"}), ["KEEP", "NATIVE_SIZE", "RESTORE"]),
    ]
    item = {
        "anyOf": [
            {
                "type": "object",
                "properties": {"decision": {"type": "string", "enum": choices}, "kind": {"type": "string", "enum": group}},
                "required": ["decision", "kind"],
                "additionalProperties": False,
            }
            for group, choices in allowed
        ]
    }
    return {
        "type": "object",
        "properties": {"images": {"type": "object", "properties": dict.fromkeys(digests, item), "required": digests, "additionalProperties": False}},
        "required": ["images"],
        "additionalProperties": False,
    }


def quality_result(value, digests):
    if not isinstance(value, dict) or set(value) != {"images"} or not isinstance(value["images"], dict) or set(value["images"]) != set(digests):
        raise CodexExecutionError("Bildprüfung gehört nicht vollständig zu ihren Referenzen")
    for item in value["images"].values():
        if not isinstance(item, dict) or set(item) != {"decision", "kind"}:
            raise CodexExecutionError("Ungültiger Bildprüfungsvertrag")
        if (
            not isinstance(item["decision"], str)
            or item["decision"] not in decisions
            or not isinstance(item["kind"], str)
            or item["kind"] not in kinds
        ):
            raise CodexExecutionError("Ungültige Bildentscheidung")
        if item["kind"] in {"TECHNICAL", "ICON"} and item["decision"] == "RESTORE":
            raise CodexExecutionError("Technische Originaldetails dürfen nicht generativ erfunden werden")
        if item["decision"] == "AUTHENTIC_REQUIRED" and item["kind"] not in {"TECHNICAL", "ICON"}:
            raise CodexExecutionError("Fotografische Restaurierungen dürfen nicht durch eine technische Bildentscheidung übersprungen werden")
        if item["decision"] == "REBUILD" and item["kind"] != "TECHNICAL":
            raise CodexExecutionError("Faktengeführte technische Rekonstruktion benötigt eine technische Originalabbildung")
    return [value["images"][digest] for digest in digests]


restoration_schema = {
    "type": "object",
    "properties": {"image_path": {"type": ["string", "null"]}, "image_generated": {"type": "boolean"}},
    "required": ["image_path", "image_generated"],
    "additionalProperties": False,
}
