def executable_contract_cases(payload, issues):
    groups = {"tour": "tours", "download": "downloads", "form": "forms", "catalog": "catalogs", "locations": "collections"}
    blocked = set()
    for case in payload["cases"]:
        for step in case["steps"]:
            group = groups.get(step["kind"])
            if group and not any(entry["id"] == step["value"] and entry["case_id"] == case["id"] for entry in payload.get(group, [])):
                blocked.add(case["id"])
                issues.append(
                    {
                        "path": case["path"],
                        "code": "check-not-executable",
                        "check": group,
                        "case": case["id"],
                        "message": "Der erforderliche konkrete Funktionsvertrag fehlt; unabhängige Fälle werden ausgeführt.",
                    }
                )
            if (
                step["kind"] == "frame"
                and step["value"].startswith("https:")
                and not any(entry["frame_url"] == step["value"] and entry["case_id"] == case["id"] for entry in payload.get("maps", []))
            ):
                blocked.add(case["id"])
    if blocked:
        payload["blocked_cases"] = sorted(blocked)
        for group in [*groups.values(), "maps"]:
            if group in payload:
                values = [entry for entry in payload[group] if entry["case_id"] not in blocked]
                if values:
                    payload[group] = values
                else:
                    del payload[group]
