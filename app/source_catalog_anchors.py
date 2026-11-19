import re

from app.source_errors import SourceUnavailable


def catalog_original_anchors(page, state):
    elements = page["interactive_elements"]
    trigger = elements[state["control"]]["attributes"].get("id")
    expected = "kat" + str(state["category"])
    panels = [entry for entry in elements if entry["attributes"].get("id") == expected]
    if trigger is None and not panels:
        return {"trigger": None, "panel": None}
    if not isinstance(trigger, str) or not re.fullmatch(r"[^\s\x00-\x1f\x7f]{1,128}", trigger) or len(panels) != 1:
        raise SourceUnavailable("Originalkatalog benötigt seine vollständig erfassten eindeutigen Sprungziele")
    if panels[0]["tag"] != "div" or trigger == expected:
        raise SourceUnavailable("Originalkatalog besitzt keine eindeutig getrennte Auswahl und Inhaltsfläche")
    if sum(entry["attributes"].get("id") == trigger for entry in elements) != 1:
        raise SourceUnavailable("Originalkatalog besitzt widersprüchliche Sprungziele")
    return {"trigger": trigger, "panel": expected}
