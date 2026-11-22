from app.source_audit_requests import original_audit_requests
from app.source_function_inventory import inventory_digest
from app.source_scripts import script_origin


def map_menu_binding(original):
    return inventory_digest(
        {
            "map_menu_policy": 1,
            "frame_url": original["frame_url"],
            "document": original["response_sha256"],
            "layers": [(layer["url"], layer["response_sha256"]) for layer in original["layers"]],
        }
    )


def confirmed_map_menus(original, views):
    expected = {original["url"]: original["response_sha256"], **{layer["url"]: layer["response_sha256"] for layer in original["layers"]}}
    confirmed = []
    origin = script_origin(original["url"])
    for view, _ in views:
        requests = original_audit_requests(view["requests"])
        if any(
            entry["resource_type"] in {"script", "stylesheet"} and entry["status"] != "ARCHIVED" and script_origin(entry["url"]) == origin
            for entry in requests
        ):
            raise ValueError("Die Darstellung der Kartenmenüs benötigt noch nicht gesicherte Skripte oder Stylesheets ihres Originalanbieters")
        fetched = {entry["url"]: entry["sha256"] for entry in requests if entry["status"] == "ARCHIVED" and entry["method"] == "GET"}
        menus = view.get("map_menus") or {}
        if any(fetched.get(url) != digest for url, digest in expected.items()):
            raise ValueError("Originalkarte oder Kartenebenen wurden nicht aus den zugehörigen unveränderten Originalantworten geladen")
        if menus.get("issues") != [] or not menus.get("expanded") or not menus.get("initial"):
            raise ValueError("Original-Kartenmenüs unvollständig bedient: " + str(menus.get("issues", ""))[:800])
        panels = menus.get("panels", [])
        if [panel.get("name") for panel in panels] != ["share", "about", "print", "backgrounds"]:
            raise ValueError("Kartenprüfung benötigt die konkreten Beobachtungen jedes erweiterten Originalmenüs")
        for panel in panels:
            if type(panel.get("offered")) is not bool or panel["offered"] != bool(panel["content"] or panel["controls"]):
                raise ValueError("Sichtbarkeit und erfasster Zustand des Original-Kartenmenüs stimmen nicht überein")
        for row in menus.get("layer_switches", []):
            counts = [row.get(key) for key in ("before", "toggled", "restored")]
            if any(type(count) is not int or count < 0 for count in counts) or counts[0] != counts[2]:
                raise ValueError("Ebenenschalter der Originalkarte besitzt keinen nachvollziehbaren vorherigen und wiederhergestellten Zustand")
        confirmed.append({"width": view["width"], **menus})
    if [entry["width"] for entry in confirmed] != [1440, 390]:
        raise ValueError("Bedienbelege der Originalkarte benötigen Desktop und Mobil")
    return confirmed


def include_map_menu_evidence(context, review, page):
    pages = review.get("map_menu_browser", {}).get("pages", {})
    evidence = []
    for original in (page or {}).get("embedded_maps", []):
        key = map_menu_binding(original)
        if row := pages.get(key):
            if row["observations_sha256"] != inventory_digest(row["observations"]):
                raise ValueError("Gesicherte Beobachtung der Kartenmenüs hat sich verändert")
            evidence.append({"control": original["control"], "url": original["frame_url"], "binding": key, "views": row["observations"]})
    if evidence:
        context["original_map_menus"] = evidence
