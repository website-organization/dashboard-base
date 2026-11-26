import json


def hidden_media_candidates(context):
    items = [item for group in context.get("groups", []) for item in group["items"]]
    capabilities = json.dumps([entry.get("source", {}) for entry in context.get("capabilities", [])], ensure_ascii=False)
    candidates = []
    for item in items:
        if item["kind"] != "MEDIA" or not isinstance(item.get("source"), dict):
            continue
        source = item["source"]
        url = source.get("url")
        if item["kind"] != "MEDIA" or source.get("initially_hidden") is not True or not isinstance(url, str) or url in capabilities:
            continue
        rendered = [entry for entry in items if entry["kind"] == "RENDERED_MEDIA" and entry.get("source", {}).get("url") == url]
        widths = {origin.get("width") for entry in rendered for origin in entry.get("origins", [])}
        if not rendered or not {1440, 390} <= widths:
            continue
        if any(entry["source"].get("width") != 0 or entry["source"].get("height") != 0 for entry in rendered):
            continue
        candidates.append({"url": url, "positions": [item["id"], *(entry["id"] for entry in rendered)], "viewports": [1440, 390]})
    return candidates


def hidden_media_instructions(context):
    if not context.get("hidden_media_candidates"):
        return ""
    return (
        " hidden_media_candidates benennt im Quellbestand verborgene Medien, die in beiden Originalansichten keine sichtbare Fläche haben. "
        "Dies beweist allein noch keine Funktionslosigkeit. Prüfe Originalskripte, Stylesheets und erfasste Interaktionszustände darauf, "
        "ob diese Medien eine tatsächliche Besucherinformation oder Funktion besitzen. Verborgene Dialoginhalte, responsive Elemente "
        "und später bedienbare Zustände müssen erhalten bleiben. Ohne belegten Besucherzweck darfst du ausschließlich die genannten "
        "Positionen durch ausdrückliche OMIT-overrides begründet auslassen; dies ist eine Ausnahme vom allgemeinen MEDIA-OMIT-Verbot. "
        "Dokumentiere Herkunft, fehlende Nutzung und den ausbleibenden Informations- und Funktionsverlust in reason und acceptance. "
        "Erfinde keinen aufklappbaren Bereich, keine Sprachwahl und keine sonstige Oberfläche nur zur Präsentation ungenutzter Originalreste. "
        "Die unabhängige Prüfung muss die begründete Auslassung gegen die Originalbelege bestätigen; Sichtbarkeit allein genügt nicht. "
    )
