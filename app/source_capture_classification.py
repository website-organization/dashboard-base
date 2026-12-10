from urllib.parse import urldefrag


def recorded_original_problem(state, summary, finding):
    kind = finding.get("kind", "")
    value = finding.get("value")
    if kind.startswith("RESOURCE_") and isinstance(value, dict):
        url = urldefrag(value.get("url", ""))[0]
        for address, response in state.get("original_resources", {}).get("responses", {}).items():
            if url not in {urldefrag(address)[0], urldefrag(response.get("final_url", ""))[0]}:
                continue
            if response.get("status") == "UNAVAILABLE" and response.get("http_status") in {404, 410}:
                return "ORIGINAL_RESOURCE_UNAVAILABLE"
    if (
        kind == "RENDER_ERROR"
        and isinstance(value, str)
        and value.startswith("ORIGINAL_SCRIPT_ERROR:")
        and summary.get("capture_scope") == "FUNCTION_INTENT"
        and summary.get("intent_complete") is True
    ):
        return "ORIGINAL_REPLAY_ERROR"
    return None
