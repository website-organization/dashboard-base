from collections import Counter

from app.source_text_normalization import normalized_text


def catalog_content_differences(view, state):
    identity = ("id", "category", "language", "trigger", "url", "response_sha256", "script_sha256")
    if state is None or any(key not in state or view.get(key) != state[key] for key in identity):
        return ["source"]
    differences = []
    if normalized_text(" ".join(view["texts"])) != normalized_text(" ".join(state["text"])):
        differences.append("texts")
    original = [(link["url"], normalized_text(link["text"])) for link in state["links"]]
    rendered = [(link["url"], normalized_text(link["text"])) for link in view["links"]]
    if original != rendered:
        differences.append("links")
    return differences


def catalog_content_comparison(context):
    sources = [
        source["catalog_state"]
        for cap in context["capabilities"]
        if isinstance(source := cap["source"], dict) and isinstance(source.get("catalog_state"), dict)
    ]
    if not sources and not any(group.get("kind") == "CATALOG_VIEW" for group in context["groups"]):
        return None
    states = {state["id"]: state for state in sources}
    if len(states) != len(sources):
        return {"ambiguous_source_ids": sorted(key for key, count in Counter(state["id"] for state in sources).items() if count > 1)}
    observed, findings = Counter(), []
    for group in context["groups"]:
        if group.get("kind") != "CATALOG_VIEW":
            continue
        for item in group["items"]:
            view = item["source"]
            state = states.get(view["id"])
            differences = catalog_content_differences(view, state)
            for origin in item["origins"]:
                if origin.get("collection") != "rendered" or origin.get("page") != context["page_index"] or origin.get("control") != view["id"]:
                    differences = [*differences, "origin"]
                    continue
                observed[view["id"], origin["width"]] += 1
            if differences:
                findings.append({"position": item["id"], "category": view["id"], "fields": differences})
    widths = [entry["width"] for entry in context.get("visual_evidence", [])]
    expected_widths = {390, 1440}
    expected = {(key, width) for key in states for width in expected_widths}
    counts = [
        {"category": key, "viewport": width, "observed": observed[key, width], "expected": int((key, width) in expected)}
        for key, width in sorted(expected | set(observed))
        if observed[key, width] != int((key, width) in expected)
    ]
    return {
        "categories": len(states),
        "viewports": widths,
        **({"viewport_evidence_counts": dict(Counter(widths))} if sorted(widths) != sorted(expected_widths) else {}),
        "observations": observed.total(),
        "coverage_differences": counts,
        "content_differences": findings,
    }
