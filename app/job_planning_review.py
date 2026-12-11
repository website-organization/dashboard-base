from app.job_capture_summary import raw_metadata_value


def planning_report_review(values, fields):
    names = (
        "pipeline",
        "independent_website",
        "round_findings",
        "website_planning",
        "website_planning_findings",
        "lead_git",
        "phase_retry_cleanup",
        "manual_approval",
    )
    review = {key: values.unpack(fields[key]) for key in names if key in fields}
    results = raw_metadata_value(values, fields.get("phase_results")) or {}
    review["phase_results"] = {}
    for number, rounds in results.items():
        rounds = raw_metadata_value(values, rounds) or {}
        selected = {}
        for phase in ("5", "6"):
            record = raw_metadata_value(values, rounds.get(phase)) or {}
            data = raw_metadata_value(values, record.get("data")) or {}
            state = raw_metadata_value(values, data.get("state")) or {}
            selected[phase] = {"data": {"state": {"website_planning": values.unpack(state.get("website_planning", {}))}}}
        inspection = raw_metadata_value(values, rounds.get("4")) or {}
        areas = raw_metadata_value(values, inspection.get("areas")) or {}
        selected["4"] = {"areas": {}}
        for area, entry in areas.items():
            entry = raw_metadata_value(values, entry) or {}
            selected["4"]["areas"][area] = {key: values.unpack(entry[key]) for key in ("status", "evidence", "findings") if key in entry}
        review["phase_results"][number] = selected
    return review
