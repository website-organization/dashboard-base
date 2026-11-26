def job_acceptance_plan(review):
    plan = review.get("acceptance", {}).get("plan")
    if not plan:
        return None
    function_pages = plan.get("function_plans", review.get("function_planning", {}).get("pages", {}))
    return {
        "complete": plan.get("complete") is True,
        "original_sha256": plan.get("identity", {}).get("original"),
        "website_sha256": plan.get("identity", {}).get("website"),
        "pages": [
            {
                "source_page": entry["source_page"],
                "original_url": entry["source_url"],
                "path": entry["path"],
                "language": entry.get("language"),
                "viewports": entry["viewports"],
                "cases": [
                    {key: case[key] for key in ("id", "path", "description")}
                    for case in function_pages.get(str(entry["source_page"]), {}).get("cases", [])
                ],
            }
            for entry in plan.get("originals", [])
        ],
    }
