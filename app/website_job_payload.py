def valid_website_payload(kind, payload):
    if kind not in {"BUILD", "PREVIEW", "UPDATE"} or not isinstance(payload, dict):
        return False
    key = "update_request_id" if kind == "UPDATE" else "build_id"
    keys = {key, "admin_change"} if kind == "UPDATE" and payload.get("admin_change") is True else {key}
    identifier = payload.get(key)
    return set(payload) == keys and type(identifier) is int and 1 <= identifier <= 2147483647
