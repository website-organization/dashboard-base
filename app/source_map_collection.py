import re
from urllib.parse import parse_qsl, urlsplit

from app.source_function_inventory import inventory_digest
from app.source_map_markup import map_content_text, map_markup
from app.source_map_presentation import collection_presentation
from app.source_umap_document import umap_geometry_valid


def empty_popup_template_changes(value):
    locations = [(value["configuration"]["properties"], ["configuration", "properties"])]
    for index, layer in enumerate(value["layers"]):
        locations.append((layer["data"].get("_umap_options", {}), ["layers", index, "data", "_umap_options"]))
        for number, feature in enumerate(layer["data"]["features"]):
            path = ["layers", index, "data", "features", number, "properties", "_umap_options"]
            locations.append((feature["properties"].get("_umap_options", {}), path))
    return [
        {
            "kind": "EMPTY_POPUP_TEMPLATE_REPLACED",
            "source_path": [*path, "popupContentTemplate"],
            "original": "",
            "replacement": "Vollständige erfasste Standortnamen, Beschreibungen, Kontakte und Medien im zugänglichen Detailbereich.",
            "original_runtime": "UNVERIFIED_CONFIGURATION_ONLY",
        }
        for properties, path in locations
        if properties.get("popupContentTemplate") == ""
    ]


def collection_backgrounds(value, media):
    result, changes = [], []
    originals = value["configuration"]["properties"].get("tilelayers", [])
    if not isinstance(originals, list) or not originals or len(originals) > 64:
        raise ValueError("Originalkarte benötigt ihre vollständig erfasste Hintergrundauswahl")
    for original in originals:
        if not isinstance(original, dict) or not isinstance(original.get("name"), str) or not 0 < len(original["name"].strip()) <= 500:
            raise ValueError("Originalkartenhintergrund benötigt einen vollständigen begrenzten Namen")
        template = original.get("url_template", "")
        if not isinstance(template, str) or not 0 < len(template) <= 4096:
            raise ValueError("Originalkartenhintergrund benötigt seine vollständige begrenzte Adresse")
        minimum, maximum = original.get("minZoom", 0), original.get("maxZoom", 19)
        if type(minimum) is not int or type(maximum) is not int or not 0 <= minimum <= maximum <= 22 or maximum < 1:
            raise ValueError("Originalkartenhintergrund benötigt seine tatsächlichen gültigen Zoomgrenzen")
        if original.get("tms") not in {None, False}:
            raise ValueError("Originalkartenhintergrund benötigt die gesonderte Übernahme seiner abweichenden Kachelprojektion")
        if template.startswith("//"):
            template = "https:" + template
        legacy = r"https://(\{s\}|[abc])\.tile\.openstreetmap\.de/tiles/osmde/\{z\}/\{x\}/\{y\}\.png"
        if re.fullmatch(legacy, template):
            replacement = template.replace("/tiles/osmde/", "/")
            changes.append({"kind": "BACKGROUND_ADDRESS_UPDATE", "original": template, "replacement": replacement})
            template = replacement
        parsed = urlsplit(re.sub(r"\{[a-z]+\}", "0", template))
        protected = {"apikey", "token", "accesstoken", "key", "appid", "subscriptionkey", "secret", "clientsecret", "signature"}
        unsafe = any(re.sub(r"[-_]", "", key).casefold() in protected for key, _ in parse_qsl(parsed.query, keep_blank_values=True))
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or unsafe or "cartodb-basemaps-" in parsed.hostname:
            changes.append({"kind": "BACKGROUND_REPLACEMENT_REQUIRED", "name": original.get("name", ""), "original": template})
            continue
        attribution, deviations = map_markup(original.get("attribution", ""), value["url"], media)
        if deviations:
            raise ValueError("Kartenlizenzangaben benötigen eine gesonderte Zielprüfung")
        result.append(
            {
                "id": inventory_digest(original)[:20],
                "name": original["name"],
                "template": template,
                "maximumZoom": maximum,
                "minimumZoom": minimum,
                "attribution": attribution,
            }
        )
    primary = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    ordered = sorted(result, key=lambda entry: entry["template"] != primary)
    if not ordered or ordered[0]["template"] != primary:
        raise ValueError("Originalkarte besitzt noch keine belegte schlüssellose Ersatzkarte")
    changes.append({"kind": "DEFAULT_BACKGROUND", "original": value["configuration"]["properties"].get("tilelayer"), "replacement": primary})
    return ordered, changes


def map_collection_data(value, media_library, language):
    if language.split("-", 1)[0].lower() not in {"de", "en", "fr", "es", "ru"}:
        raise ValueError("Originalkarte benötigt eine Übersetzung ihrer Bedienoberfläche")
    media = {url: entry for entry in media_library for url in [entry["url"], *entry.get("source_urls", [])]}
    properties = value["configuration"]["properties"]
    if properties.get("popupContentTemplate") or properties.get("popupTemplate") not in {None, "Default"}:
        raise ValueError("Originalkarte benötigt die vollständige Übernahme ihrer eigenen Popup-Vorlage")
    locations, layers, changes, identifiers = [], [], empty_popup_template_changes(value), set()
    for layer in value["layers"]:
        options = layer["data"].get("_umap_options", {})
        configured = next((entry["properties"] for entry in properties.get("datalayers", []) if entry["id"] == layer["id"]), {})
        settings = {**configured, **options}
        name = settings.get("name") or str(len(layers) + 1)
        layers.append({"id": layer["id"], "name": name, "visible": settings.get("displayOnLoad") is not False})
        if options.get("popupContentTemplate") or options.get("popupTemplate") not in {None, "Default"}:
            raise ValueError("Originale Kartenebene benötigt die Übernahme ihrer eigenen Popup-Vorlage")
        for feature in layer["data"]["features"]:
            if feature["geometry"]["type"] != "Point" or not umap_geometry_valid(feature["geometry"]):
                raise ValueError("Originalkarte benötigt die gesonderte vollständige Übernahme ihrer Linien oder Flächen")
            original, preferences = feature["properties"], feature["properties"].get("_umap_options", {})
            if preferences.get("popupContentTemplate") or preferences.get("popupTemplate") not in {None, "Default"}:
                raise ValueError("Originaler Standort benötigt die Übernahme seiner eigenen Popup-Vorlage")
            if set(original) - {"name", "description", "_umap_options", "extent"}:
                raise ValueError("Originaler Standort besitzt zusätzliche noch nicht zugeordnete Informationen")
            name_nodes, name_changes = map_markup(original.get("name", ""), value["url"], media, original)
            content, deviations = map_markup(original.get("description", ""), value["url"], media, original)
            name = " ".join(map_content_text(name_nodes).split())
            identifier = str(feature.get("id") or inventory_digest(feature)[:20])
            if not name or identifier in identifiers or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", identifier):
                raise ValueError("Originaler Kartenstandort besitzt keine vollständige eindeutige Zuordnung")
            longitude, latitude = feature["geometry"]["coordinates"][:2]
            if abs(latitude) > 85:
                raise ValueError("Polarer Originalstandort benötigt eine geeignete eigene Kartenprojektion")
            identifiers.add(identifier)
            locations.append(
                {
                    "id": identifier,
                    "layer": layer["id"],
                    "name": name,
                    "latitude": latitude,
                    "longitude": longitude,
                    "color": preferences.get("color") or options.get("color") or properties.get("color") or "DodgerBlue",
                    "content": content,
                    "original": feature,
                }
            )
            changes.extend({**entry, "feature": identifier} for entry in [*name_changes, *deviations])
    backgrounds, background_changes = collection_backgrounds(value, media)
    longitude, latitude = value["configuration"]["geometry"]["coordinates"][:2]
    result = {
        "id": "source-map-" + str(properties["id"]),
        "title": properties["name"],
        "language": language,
        "latitude": latitude,
        "longitude": longitude,
        "zoom": properties.get("zoom", 3),
        "locations": locations,
        "layers": layers,
        "backgrounds": backgrounds,
        **collection_presentation(value, media),
    }
    changes.extend(background_changes)
    changes.append({"kind": "SINGLE_ACCESSIBLE_DETAIL_PANEL", "reason": "Vollständige Standortansicht ohne überlappende alte Popups."})
    return result, {"source_sha256": inventory_digest(value), "changes": changes, "complete_function_approval": False}
