import json
from datetime import UTC, datetime
from time import monotonic


def tool_reply(server, message, access, observe=None):
    params = message["params"]
    started = monotonic()
    record = {"tool": params["tool"], "started_at": datetime.now(UTC).isoformat(), "status": "RUNNING"}
    arguments = params["arguments"] if isinstance(params["arguments"], dict) else {}
    record["arguments"] = {key: value for key, value in arguments.items() if key in {"name", "path", "offset", "limit"}}
    if observe:
        observe({"tool_call": record})
    try:
        value = access.call(params["tool"], params["arguments"])
        success = True
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        value = {
            "error": str(error),
            "path": getattr(error, "path", None),
            "action": "Beachte Fehlermeldung und Werkzeugschema; korrigiere die Parameter vor dem nächsten Aufruf.",
        }
        success = False
    if observe and params["tool"] in {"write_website_files", "sharpen_website_image", "validate_implementation"}:
        observe({"files": sorted(access.written), "validation": {"status": "PASSED", **access.validation} if access.validation else None})
    if success and params["tool"] == "inspect_website_image":
        content = [
            {"type": "inputText", "text": json.dumps(value["metadata"], ensure_ascii=False)},
            {"type": "inputImage", "imageUrl": value["image_url"]},
        ]
        value = value["metadata"]
        if observe:
            observe({"image_inspection": value})
    else:
        content = [{"type": "inputText", "text": json.dumps(value, ensure_ascii=False)}]
    record = {**record, "finished_at": datetime.now(UTC).isoformat(), "seconds": round(monotonic() - started, 3), "status": "REPLY_PENDING"}
    if observe:
        observe({"tool_call": record, **({"tool_error": {**record, "error": value["error"]}} if not success else {})})
    server.send({"id": message["id"], "result": {"success": success, "contentItems": content}})
    if observe:
        observe({"tool_call": {**record, "status": "COMPLETED" if success else "FAILED", "replied_at": datetime.now(UTC).isoformat()}})
    outcome = {"success": success}
    if isinstance(value, dict):
        outcome.update({key: value[key] for key in ("error", "busy", "claimed", "written", "status", "path", "sha256") if key in value})
    return outcome
