comparison_finding_kinds = frozenset(
    {
        "CAPTURED_TEXT_NOT_RENDERED",
        "CAPTURED_LINK_NOT_RENDERED",
        "RENDERED_TEXT_NOT_CAPTURED",
        "RENDERED_LINK_NOT_CAPTURED",
        "RENDERED_CONTROL_NOT_CAPTURED",
        "TITLE_DIFFERS",
        "LANGUAGE_DIFFERS",
    }
)


def collects_function_intent(state):
    return state.get("source_intent_policy") == 1 or state.get("original_audit", {}).get("capture_scope") == "FUNCTION_INTENT"


def capture_observation_kind(kind):
    return kind.startswith("RESOURCE_") or kind in {"RENDER_ERROR", "ORIGINAL_CONTROL_EMPTY"}


def collected_original_catalogue(catalogue):
    items = [
        item
        for item in catalogue["items"]
        if item["kind"] != "FINDING"
        or item["source"].get("kind") not in comparison_finding_kinds
        and not capture_observation_kind(item["source"].get("kind", ""))
    ]
    return (
        {**catalogue, "items": items, "references": sum(len(item["origins"]) for item in items)}
        if len(items) != len(catalogue["items"])
        else catalogue
    )
