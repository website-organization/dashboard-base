def current_browser_pages(review):
    execution = review.get("function_execution", {})
    identity = execution.get("identity", {})
    release = review.get("validated_release")
    if not release or any(not release.get(key) or identity.get(key) != release.get(key) for key in ("commit", "sequence", "source_tree")):
        return 0
    planning = review.get("function_planning", {})
    if any(not planning.get(key) or identity.get(key) != planning.get(key) for key in ("source_sha256", "website_sha256", "planner_sha256")):
        return 0
    return len(execution.get("pages", {}))
