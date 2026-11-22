from collections import defaultdict
from urllib.parse import urldefrag

from app.rebuild_asset_styles import stylesheet_asset_destinations
from app.source_function_inventory import inventory_digest

asset_position_kinds = {"MEDIA", "RENDERED_MEDIA", "RESOURCE", "MAP_ASSET"}


def local_asset_index(materials):
    by_url, by_path = defaultdict(set), {}
    for key in ("media", "downloads"):
        for asset in materials.get(key, []):
            path, digest = asset.get("path"), asset.get("sha256")
            if not path or not digest or materials.get("files", {}).get(path) != digest:
                continue
            if key == "downloads" and asset.get("kind") != "FILE":
                continue
            by_path[path] = [path, digest]
            for url in (asset.get("url"), asset.get("final_url"), *asset.get("source_urls", [])):
                if url:
                    by_url[urldefrag(url)[0]].add(path)
    return by_url, by_path


def planning_asset_destinations(context):
    materials = context.get("prepared_materials", {})
    groups = [group for group in context["groups"] if group["kind"] in asset_position_kinds]
    if sum(len(group["items"]) for group in groups) < 64:
        return {}
    by_url, by_path = local_asset_index(materials)
    if not by_path:
        return {}
    paths = sorted(by_path)
    numbers = {path: index for index, path in enumerate(paths)}
    urls = {urldefrag(item["source"]["url"])[0] for group in groups for item in group["items"] if item["source"].get("url")}
    referenced, files, rules = stylesheet_asset_destinations(materials, urls)
    positions, css_positions = {}, {}
    for group in groups:
        indexes, css_indexes = [], []
        for item in group["items"]:
            source = item["source"]
            original = source.get("url")
            normalized = urldefrag(original)[0] if original else None
            matches = by_url.get(normalized, ())
            css_indexes.append(referenced.get(normalized, []))
            indexes.append(sorted(numbers[path] for path in matches))
        positions[group["kind"]] = indexes
        css_positions[group["kind"]] = css_indexes
    return {
        "original_asset_destinations": {
            "coverage_sha256": inventory_digest(groups),
            "paths": [by_path[path] for path in paths],
            "position_path_indices": positions,
            **({"stylesheet_references": files, "css_rules": rules, "position_css_indices": css_positions} if rules else {}),
            "format": (
                "position_path_indices[kind] besitzt genau eine Zeile je Originalposition dieser Gruppe, in identischer Reihenfolge. "
                "Jede darin benannte Nummer verweist auf [Dateipfad, Prüfsumme] in paths. Zuordnung beruht auf exakter Original-URL "
                "oder vorbereiteter Originalvariante. Original-ID und sämtliche Herkunftsvorkommen stehen in der Gruppenposition. "
                "Keine Pfadzuordnung ist ein Prüfhinweis: Ziehe Originalantwort, Einbindung und konkrete Funktion heran und entscheide, "
                "welche Information erhalten bleibt, welcher technische Baustein durch welche konkrete Funktion ersetzt wird "
                "und wo eine fehlende Ressource den Nachbau blockiert. Mehrere Pfade brauchen eine eindeutige Auswahl. "
                "position_css_indices verweist auf css_rules [Dateiindex, Zeile, Spalte, Selektor]; der Dateiindex führt zu "
                "stylesheet_references [Original-URL, Prüfsumme]. Eine CSS-Referenz zeigt die Einbindung, nicht ihre Sichtbarkeit. "
                "Prüfe Besucherfunktion und Ersatz anhand dieser Regel, ihrer Zustände und der konkreten ursprünglichen Seite. "
                "Gruppenentscheidungen sind nur dann ausreichend, wenn jede zugehörige Position dieselbe überprüfbare Regel erfüllt. "
                "Einzelabweichungen werden über ihre eigene Original-ID konkret entschieden."
            ),
        }
    }
