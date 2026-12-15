import json


def tool_reply(server, message, access, observe=None):
    params = message["params"]
    try:
        value = access.call(params["tool"], params["arguments"])
        success = True
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        value = {"error": str(error), "path": getattr(error, "path", None), "action": "Korrigiere den Fehler und versuche erneut zu schreiben."}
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
    server.send({"id": message["id"], "result": {"success": success, "contentItems": content}})
    outcome = {"success": success}
    if isinstance(value, dict):
        outcome.update({key: value[key] for key in ("error", "busy", "claimed", "written", "status", "path", "sha256") if key in value})
    return outcome
