from app.admin_test_catalog import group_names, unit_metadata


def grouped_report(identifiers, checks, terminal_status=None):
    records = []
    by_id = {check["id"]: check for check in checks}
    group_ids = list(dict.fromkeys(unit_metadata.get(identifier, {}).get("group", "historical") for identifier in identifiers))
    for group_id in group_ids:
        selected = [identifier for identifier in identifiers if unit_metadata.get(identifier, {}).get("group", "historical") == group_id]
        completed = [by_id[identifier] for identifier in selected if identifier in by_id and by_id[identifier]["status"] in {"PASSED", "FAILED"}]
        status = "PASSED" if len(completed) == len(selected) else "RUNNING" if any(identifier in by_id for identifier in selected) else "QUEUED"
        if any(check["status"] == "FAILED" for check in completed):
            status = "FAILED"
        elif len(completed) < len(selected) and terminal_status in {"FAILED", "CANCELLED"}:
            status = terminal_status
        records.append(
            {
                "id": group_id,
                "name": group_names.get(group_id, "Frühere Prüfungen"),
                "total": len(selected),
                "completed": len(completed),
                "status": status,
                "duration_ms": sum(check.get("duration_ms") or 0 for check in completed),
            }
        )
    return records
