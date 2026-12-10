from email.message import Message


def unavailable_original_styles(state):
    responses = state.get("original_resources", {}).get("responses", {})
    documented = set()
    for page in state.get("source", {}).get("pages", []):
        invalid = []
        for entry in page.get("media", []):
            if entry.get("kind") != "stylesheet":
                continue
            response = responses.get(entry["url"], {})
            message = Message()
            message["Content-Type"] = response.get("content_type", "")
            if response.get("status") == "CAPTURED" and response.get("sha256") and message.get_content_type() == "text/html":
                invalid.append(entry["url"])
        for error in page.get("capture_errors", []):
            if "Verknüpftes Website-Stylesheet ist kein CSS" not in error or not invalid:
                continue
            errors = error.split("; ")
            if all("Verknüpftes Website-Stylesheet ist kein CSS" in entry for entry in errors) and (
                all(address in error for address in invalid) or error == "styles: Verknüpftes Website-Stylesheet ist kein CSS"
            ):
                documented.add(page["url"] + ": " + error)
    return documented
