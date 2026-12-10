import re

from app.source_audit_reconciliation import reconcile_original_view
from app.source_intent_observations import validate_function_intents

interaction_observation_policy = 1


def validate_interaction_observation(view, page):
    value = view.get("interactions")
    if isinstance(value, dict) and value.get("policy") == 2:
        return validate_function_intents(value, view["document"])
    fields = {"policy", "complete", "states", "pending", "limitations", "continuation", "observed", "queued", "omitted", "previous_sha256"}
    if not isinstance(value, dict) or set(value) != fields or type(value["policy"]) is not int or value["policy"] != 1:
        raise ValueError("Allgemeine Originalbedienung benötigt ihren gebundenen Zustandserfassungsnachweis")
    if type(value["complete"]) is not bool or type(value["pending"]) is not int or not 0 <= value["pending"] <= 100000:
        raise ValueError("Allgemeine Zustandserfassung besitzt keine begrenzte tatsächliche Restmenge")
    if not isinstance(value["continuation"], list) or len(value["continuation"]) > 8192:
        raise ValueError("Fortsetzung der Originalzustände überschreitet ihre Auftragsgrenze")
    if type(value["omitted"]) is not int or not 0 <= value["omitted"] <= 100000 or value["pending"] != len(value["continuation"]) + value["omitted"]:
        raise ValueError("Fortsetzung der Originalzustände besitzt eine widersprüchliche Restmenge")
    for field in ("observed", "queued"):
        if (
            not isinstance(value[field], list)
            or len(value[field]) > 16384
            or any(not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{64}", key) for key in value[field])
        ):
            raise ValueError("Originalzustandsgraph besitzt keine begrenzten eindeutigen Zustandskennungen")
    if value["previous_sha256"] is not None and not re.fullmatch(r"[a-f0-9]{64}", str(value["previous_sha256"])):
        raise ValueError("Fortgesetzte Originalzustände benötigen ihren gesicherten Vorgänger")
    if value["complete"] != (value["pending"] == 0):
        raise ValueError("Unvollständige Zustandserfassung darf keine vollständige Abdeckung behaupten")
    if not isinstance(value["limitations"], list) or not 1 <= len(value["limitations"]) <= 8:
        raise ValueError("Originalbedienung benötigt ihre tatsächlich geltenden Erfassungsgrenzen")
    if any(not isinstance(entry, str) or not re.fullmatch(r"[A-Z_]{1,100}", entry) for entry in value["limitations"]):
        raise ValueError("Originalbedienung besitzt keine begrenzten Erfassungsgrenzen")
    if not isinstance(value["states"], list) or len(value["states"]) > 96:
        raise ValueError("Allgemeine Originalzustände überschreiten ihre Auftragsgrenze")
    for state in value["states"]:
        expected = {"actions", "before_sha256", "after_sha256", "status", "document", "url", "error", "request_start", "request_end"}
        if not isinstance(state, dict) or set(state) != expected:
            raise ValueError("Originalzustand benötigt seinen vollständigen tatsächlichen Bedienpfad")
        if not isinstance(state["actions"], list) or not 1 <= len(state["actions"]) <= 8:
            raise ValueError("Originalzustand benötigt einen begrenzten Bedienpfad")
        for action in state["actions"]:
            if not isinstance(action, dict) or set(action) != {"selector", "kind", "value"}:
                raise ValueError("Originalzustandsaktion ist unvollständig")
            if action["kind"] not in {"click", "hover", "select", "press", "fill", "unavailable"}:
                raise ValueError("Originalzustandsaktion besitzt keine begrenzte lesende Bedienung")
            if any(not isinstance(action[key], str) or len(action[key]) > 8192 for key in ("selector", "value")):
                raise ValueError("Originalzustandsaktion überschreitet ihre Eingabegrenzen")
        for key in ("before_sha256", "after_sha256"):
            if key == "after_sha256" and state[key] is None and state["status"] == "UNAVAILABLE":
                continue
            if not isinstance(state[key], str) or not re.fullmatch(r"[a-f0-9]{64}", state[key]):
                raise ValueError("Originalzustand besitzt keine eindeutige Dokumentbindung")
        if not isinstance(state["url"], str) or not 0 < len(state["url"]) <= 4096:
            raise ValueError("Originalzustand besitzt keine begrenzte tatsächliche Zieladresse")
        start, end = state["request_start"], state["request_end"]
        if type(start) is not int or type(end) is not int or not 0 <= start <= end <= len(view["requests"]):
            raise ValueError("Originalzustand besitzt keine gebundenen tatsächlichen Browseranforderungen")
        if state["status"] == "CAPTURED":
            if state["error"] is not None:
                raise ValueError("Erfasster Originalzustand meldet einen widersprüchlichen Fehler")
            reconcile_original_view(page, {"document": state["document"], "requests": [], "errors": []})
        elif state["status"] != "UNAVAILABLE" or not isinstance(state["error"], str) or not 0 < len(state["error"]) <= 1000:
            raise ValueError("Nicht erfasster Originalzustand benötigt einen konkreten sichtbaren Befund")
    return value


def catalogue_interaction_states(catalogue, page, width, view):
    observation = view.get("interactions")
    if observation is None:
        return
    catalogue.add(
        "INTERACTION_COVERAGE",
        {key: value for key, value in observation.items() if key not in {"states", "functions"}},
        {"page": page, "collection": "rendered", "width": width, "field": "interactions"},
    )
    for index, function in enumerate(observation.get("functions", [])):
        catalogue.add(
            "FUNCTION_INTENT", function, {"page": page, "collection": "rendered", "width": width, "field": "function_intents", "position": index}
        )
    for index, state in enumerate(observation["states"]):
        origin = {"page": page, "collection": "rendered", "width": width, "field": "interactions", "position": index}
        catalogue.add("INTERACTION_STATE", state, origin)
        if state["document"] is None:
            continue
        for field, kind in (("texts", "TEXT"), ("links", "LINK"), ("media", "RENDERED_MEDIA")):
            for position, item in enumerate(state["document"][field]):
                catalogue.add(kind, item, {**origin, "field": field, "state": index, "position": position})
