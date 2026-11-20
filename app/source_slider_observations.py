from app.source_audit_requests import original_audit_requests, original_request_address

slider_observation_policy = 1
slider_script_sha256 = "609197fccde18e5612cd49de960dc34efca65a80cdf0050ca642725a0ebc07e4"


def requires_slider_observation(page):
    return any("cms4d_slider3" in entry.get("attributes", {}).get("class", "").split() for entry in page.get("interactive_elements", []))


def validate_original_slider_observation(value, requests, start, end):
    if not isinstance(value, dict) or set(value) != {"policy", "provider", "script_sha256", "states"}:
        raise ValueError("Original-Slider benötigt seine vollständige tatsächliche Zustandsaufnahme")
    if type(value["policy"]) is not int or value["policy"] != slider_observation_policy or value["provider"] != "CMS4D_SLIDER3":
        raise ValueError("Original-Slider besitzt keinen unterstützten aktuellen Bedienungsnachweis")
    if value["script_sha256"] != slider_script_sha256 or not any(
        entry["status"] == "ARCHIVED" and entry["resource_type"] == "script" and entry["sha256"] == slider_script_sha256
        for entry in original_audit_requests(requests)
    ):
        raise ValueError("Original-Slider benötigt sein tatsächlich gesichertes ausgeführtes Originalskript")
    states = value["states"]
    if not isinstance(states, list) or not 1 <= len(states) <= 32:
        raise ValueError("Original-Slider besitzt keine begrenzten vollständigen tatsächlichen Zustände")
    previous, totals, positions = start, {}, []
    for state in states:
        if not isinstance(state, dict) or set(state) != {"slider", "slide", "total", "action", "at", "media"}:
            raise ValueError("Original-Slider benötigt vollständig zugeordnete tatsächlich angeklickte Zustände")
        if any(type(state[key]) is not int for key in ["slider", "slide", "total", "at"]):
            raise ValueError("Original-Slider besitzt ungültige tatsächliche Zustandskennungen")
        slider, slide, total = state["slider"], state["slide"], state["total"]
        if not 0 <= slider < 8 or not 1 <= total <= 32 or not 0 <= slide < total or not previous <= state["at"] <= end:
            raise ValueError("Original-Slider besitzt fremde Zustände oder Aufnahmezeiten")
        if state["action"] != ("SINGLE_SLIDE" if total == 1 else "CLICK_INDICATOR") or totals.setdefault(slider, total) != total:
            raise ValueError("Original-Slider besitzt keine konsistente vollständige Bedienungsfolge")
        previous = state["at"]
        positions.append((slider, slide))
        media = state["media"]
        if not isinstance(media, list) or len(media) > 128:
            raise ValueError("Original-Slider besitzt zu viele gerenderte Zustandsbilder")
        for image in media:
            if not isinstance(image, dict) or set(image) != {"url", "alt", "width", "height", "natural_width", "natural_height"}:
                raise ValueError("Original-Slider benötigt die vollständigen tatsächlichen Bildmaße")
            original_request_address(image["url"])
            if not isinstance(image["alt"], str) or len(image["alt"]) > 8192:
                raise ValueError("Original-Slider besitzt keinen begrenzten ursprünglichen Alternativtext")
            if any(type(image[key]) is not int or not 0 < image[key] <= 100000 for key in ["width", "height", "natural_width", "natural_height"]):
                raise ValueError("Original-Slider benötigt tatsächlich sichtbare unverfälschte Bildmaße")
    expected = [(slider, slide) for slider in range(len(totals)) for slide in range(totals.get(slider, 0))]
    if positions != expected or set(totals) != set(range(len(totals))):
        raise ValueError("Original-Slider hat nicht jeden Zustand vollständig genau einmal in Reihenfolge erfasst")
    return value


def refresh_slider_observation_pages(state, source):
    outdated = [
        str(index)
        for index, page in enumerate(source["pages"])
        if requires_slider_observation(page)
        and str(index) in state["pages"]
        and state["pages"][str(index)].get("slider_policy") != slider_observation_policy
    ]
    if outdated:
        for key in outdated:
            state["pages"].pop(key)
            state["attempts"].pop(key, None)
        state.pop("complete", None)
        state.pop("original_inventory_approved", None)
    return outdated
