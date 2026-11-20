import re

from app.source_audit_requests import original_audit_requests, original_request_address
from app.source_lightbox_unavailable import unavailable_original_lightboxes

lightbox_observation_policy = 1
lightbox_script_sha256 = "b017357128f9bb2b0cfd58302a9effb4ad8d9b87d49e65a3c8198517afc3b3bb"


def original_lightbox_controls(page):
    return [
        {"url": entry["attributes"]["href"], "group": entry["attributes"]["rel"], "element": index}
        for index, entry in enumerate(page.get("interactive_elements", []))
        if entry.get("tag") == "a" and re.fullmatch(r"lightbox(?:\[[^\]]{1,256}\])?", entry.get("attributes", {}).get("rel", ""), re.I)
    ]


def validate_original_lightbox_observation(value, requests, page, start, end):
    required = {"policy", "provider", "script_sha256", "states"}
    if not isinstance(value, dict) or not required <= set(value) <= required | {"unavailable"}:
        raise ValueError("Original-Bildansichten benötigen die vollständige tatsächliche Bedienungsaufnahme")
    if type(value["policy"]) is not int or value["policy"] != lightbox_observation_policy or value["provider"] != "PRETTYPHOTO":
        raise ValueError("Original-Bildansichten besitzen keinen unterstützten aktuellen Bedienungsnachweis")
    requests = original_audit_requests(requests)
    if value["script_sha256"] != lightbox_script_sha256 or not any(
        entry["status"] == "ARCHIVED" and entry["resource_type"] == "script" and entry["sha256"] == lightbox_script_sha256 for entry in requests
    ):
        raise ValueError("Original-Bildansichten benötigen das tatsächlich gesicherte ausgeführte Originalskript")
    controls, states = original_lightbox_controls(page), value["states"]
    if not 1 <= len(controls) <= 32 or not isinstance(states, list) or len(states) > 64:
        raise ValueError("Original-Bildansichten benötigen begrenzte vollständige ursprüngliche Bildaufrufe")
    unavailable = unavailable_original_lightboxes(value.get("unavailable", []), controls, page, start, end)
    opened, previous, last = [], start, None
    for state in states:
        if not isinstance(state, dict) or set(state) != {"control", "url", "group", "action", "at", "closed_at", "media"}:
            raise ValueError("Original-Bildansicht besitzt keinen vollständigen tatsächlichen Öffnungszustand")
        if any(type(state[key]) is not int for key in ["control", "at", "closed_at"]):
            raise ValueError("Original-Bildansicht besitzt ungültige Zustandskennungen oder Aufnahmezeiten")
        control = state["control"]
        if not 0 <= control < len(controls) or any(state[key] != controls[control][key] for key in ["url", "group"]):
            raise ValueError("Original-Bildansicht gehört nicht zum tatsächlichen eigenen ursprünglichen Bildaufruf")
        if not start <= state["at"] <= state["closed_at"] <= end:
            raise ValueError("Original-Bildansicht gehört nicht zur tatsächlichen Auftragslaufzeit")
        if state["action"] == "OPEN_LINK":
            if state["at"] < previous:
                raise ValueError("Original-Bildansichten besitzen überlappende Bedienungsfolgen")
            opened.append(control)
        elif (
            state["action"] != "EXPAND_IMAGE"
            or last is None
            or (
                last["control"] != control
                or last["action"] != "OPEN_LINK"
                or not last["at"] <= state["at"]
                or last["closed_at"] != state["closed_at"]
            )
        ):
            raise ValueError("Original-Bildansicht besitzt keine tatsächliche zugehörige Vergrößerungsbedienung")
        media = state["media"]
        if not isinstance(media, dict) or set(media) != {"url", "alt", "width", "height", "natural_width", "natural_height"}:
            raise ValueError("Original-Bildansicht benötigt ihre tatsächlichen unverfälschten Bildmaße")
        original_request_address(media["url"])
        if media["url"] != state["url"] or not isinstance(media["alt"], str) or len(media["alt"]) > 8192:
            raise ValueError("Original-Bildansicht zeigt ein fremdes Bild oder unbegrenzten Alternativtext")
        if any(type(media[key]) is not int or not 0 < media[key] <= 100000 for key in ["width", "height", "natural_width", "natural_height"]):
            raise ValueError("Original-Bildansicht benötigt tatsächlich sichtbare positive Bildmaße")
        if state["action"] == "EXPAND_IMAGE" and any(abs(media[key] - media["natural_" + key]) > 1 for key in ["width", "height"]):
            raise ValueError("Original-Vergrößerungsansicht muss nach Ende ihrer Animation die tatsächliche volle Bildgröße zeigen")
        if not any(entry["url"] == media["url"] and entry["status"] == "ARCHIVED" and entry["resource_type"] == "image" for entry in requests):
            raise ValueError("Original-Bildansicht benötigt die tatsächlich angeforderten gesicherten Bildbytes")
        previous, last = state["closed_at"], state
    if opened != sorted(opened) or sorted([*opened, *unavailable]) != list(range(len(controls))):
        raise ValueError("Original-Bildansichten haben nicht jeden ursprünglichen Bildaufruf vollständig genau einmal erfasst")
    events = {state["control"]: (state["at"], state["closed_at"]) for state in states if state["action"] == "OPEN_LINK"}
    events.update({control: (at, at) for control, at in unavailable.items()})
    previous = start
    for control in range(len(controls)):
        at, closed = events[control]
        if at < previous:
            raise ValueError("Original-Bildaufrufe und Leerstellenbefunde besitzen keine tatsächliche zeitliche Bedienungsfolge")
        previous = closed
    return value


def refresh_lightbox_observation_pages(state, source):
    outdated = [
        str(index)
        for index, page in enumerate(source["pages"])
        if original_lightbox_controls(page)
        and str(index) in state["pages"]
        and state["pages"][str(index)].get("lightbox_policy") != lightbox_observation_policy
    ]
    if outdated:
        for key in outdated:
            state["pages"].pop(key)
            state["attempts"].pop(key, None)
        state.pop("complete", None)
        state.pop("original_inventory_approved", None)
    return outdated
