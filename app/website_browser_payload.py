def browser_page_payload(page, path):
    cases = [{**{key: entry[key] for key in ("id", "description", "steps", "widths")}, "path": path} for entry in page["program"]["cases"]]
    payload = {"path": path, "cases": cases}
    if page.get("change_only"):
        payload["scope"] = "CHANGES"
    for key in ("downloads", "forms"):
        if key in page["program"]:
            payload[key] = page["program"][key]
    return payload
