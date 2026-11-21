import re
from urllib.parse import urlsplit

catalog_script_sha256 = "144b86ccb248aa9f2424382ac3bcc05c725e14b3579ae1f68a71a9a7c9af4d76"
catalog_script_response_sha256 = "e53573b30fd4ebe5586b9541f3ada02ae684d1a200b2cf985494b9f3a3aa355a"
catalog_trigger = re.compile(r"(?i:javascript):anw\(([1-9][0-9]{0,5}),'([a-z]{2,8})'\)")


def catalog_controls(page):
    result = []
    for index, element in enumerate(page.get("interactive_elements", [])):
        if element.get("tag") != "a":
            continue
        trigger = element.get("attributes", {}).get("href", "")
        match = catalog_trigger.fullmatch(trigger.strip())
        if match:
            result.append(
                {
                    "control": index,
                    "id": f"catalog-{match[2]}-{match[1]}",
                    "category": int(match[1]),
                    "language": match[2],
                    "trigger": trigger,
                    "label": element.get("text", ""),
                }
            )
    return result


def catalog_states_valid(page):
    states = page.get("catalog_states")
    if states is None:
        return True
    controls = catalog_controls(page)
    if not isinstance(states, list) or not 1 <= len(states) <= 64 or len(states) != len(controls):
        return False
    for state, control in zip(states, controls, strict=True):
        if not isinstance(state, dict) or any(state.get(key) != value for key, value in control.items()):
            return False
        if state.get("script_sha256") != catalog_script_sha256:
            return False
        if not isinstance(state.get("response_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", state["response_sha256"]):
            return False
        if type(state.get("bytes")) is not int or not 0 <= state["bytes"] <= 256 * 1024:
            return False
        if not isinstance(state.get("url"), str) or not state["url"].endswith("/anwendungen-produkte.asp"):
            return False
        try:
            original, target = urlsplit(page["url"]), urlsplit(state["url"])
        except ValueError:
            return False
        if target.username is not None or target.password is not None or (target.scheme, target.netloc) != (original.scheme, original.netloc):
            return False
        for field in ["links", "media"]:
            if not isinstance(state.get(field), list) or any(not isinstance(entry, dict) for entry in state[field]):
                return False
        if not isinstance(state.get("text"), list) or any(not isinstance(value, str) for value in state["text"]):
            return False
    return len({state["id"] for state in states}) == len(states)


def missing_catalog_states(source):
    result = []
    for page in source["pages"]:
        controls = catalog_controls(page)
        if controls and (not page.get("catalog_states") or not catalog_states_valid(page)):
            result.extend({"url": page["url"], **control} for control in controls)
    return result
