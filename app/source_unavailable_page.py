def unavailable_page_result(entry):
    if not isinstance(entry, dict) or not {"url", "status"} <= set(entry) <= {"url", "status", "reason"}:
        return False
    if not isinstance(entry["url"], str) or not 0 < len(entry["url"]) <= 4096:
        return False
    status, reason = entry["status"], entry.get("reason")
    if reason is None:
        return type(status) is int and status in {404, 410}
    return isinstance(reason, str) and 0 < len(reason) <= 2000 and (status is None or type(status) is int and 400 <= status <= 599)
