def unavailable_original_lightboxes(value, controls, page, start, end):
    if not isinstance(value, list) or len(value) > 32:
        raise ValueError("Nicht bedienbare Original-Bildaufrufe benötigen begrenzte tatsächliche Befunde")
    result = {}
    for entry in value:
        fields = {"control", "url", "group", "reason", "at", "width", "height"}
        if not isinstance(entry, dict) or set(entry) != fields:
            raise ValueError("Nicht bedienbarer Original-Bildaufruf benötigt seinen vollständigen tatsächlichen Befund")
        if any(type(entry[key]) is not int for key in ["control", "at", "width", "height"]):
            raise ValueError("Nicht bedienbarer Original-Bildaufruf besitzt ungültige Kennungen, Zeiten oder Maße")
        control = entry["control"]
        if not 0 <= control < len(controls) or control in result:
            raise ValueError("Nicht bedienbarer Original-Bildaufruf ist fremd oder mehrfach erfasst")
        if any(entry[key] != controls[control][key] for key in ["url", "group"]) or not start <= entry["at"] <= end:
            raise ValueError("Nicht bedienbarer Original-Bildaufruf gehört nicht zum eigenen ursprünglichen Kontrollbestand")
        if entry["reason"] != "EMPTY_CONTROL" or any(not 0 <= entry[key] <= 100000 for key in ["width", "height"]):
            raise ValueError("Original-Bildaufruf besitzt keinen belegten begrenzten Leerstellenbefund")
        element = controls[control]["element"]
        original = page["interactive_elements"][element]
        attributes = original.get("attributes", {})
        if (
            entry["width"] > 0
            and entry["height"] > 0
            or original.get("text", "").strip()
            or any(attributes.get(name, "").strip() for name in ["aria-label", "title"])
            or any(child.get("parent") == element for child in page["interactive_elements"])
        ):
            raise ValueError("Sichtbarer oder beschrifteter Original-Bildaufruf darf nicht als leere nicht bedienbare Stelle entfallen")
        result[control] = entry["at"]
    return result
