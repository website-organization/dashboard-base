import hashlib
import json
import math
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from uuid import UUID


def umap_identity(url):
    if not isinstance(url, str) or len(url) > 4096:
        return None
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    match = re.fullmatch(r"/[a-z]{2}(?:-[a-z]{2})?/map/[a-zA-Z0-9_-]+_([0-9]{1,12})/?", parsed.path)
    if (parsed.scheme, parsed.netloc) != ("https", "umap.openstreetmap.fr") or not match:
        return None
    return int(match[1])


class UmapDocument(HTMLParser):
    def __init__(self):
        super().__init__()
        self.records = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and values.get("id") == "map-settings":
            self.records.append(values.get("data-settings"))


def umap_configuration(url, content):
    if not 0 < len(content) <= 4 * 1024 * 1024 or umap_identity(url) is None:
        raise ValueError("Ursprüngliche uMap-Karte benötigt ein begrenztes öffentliches Originaldokument")
    parser = UmapDocument()
    parser.feed(content.decode("utf-8"))
    parser.close()
    if len(parser.records) != 1 or not isinstance(parser.records[0], str):
        raise ValueError("Ursprüngliche uMap-Karte besitzt keine eindeutige Kartenkonfiguration")
    configuration = json.loads(parser.records[0])
    if not isinstance(configuration, dict) or not isinstance(configuration.get("properties"), dict):
        raise ValueError("Ursprüngliche uMap-Kartenkonfiguration besitzt keine vollständigen Eigenschaften")
    properties = configuration.get("properties", {})
    json.dumps(configuration, allow_nan=False)
    if configuration.get("type") != "Feature" or properties.get("id") != umap_identity(url):
        raise ValueError("Ursprüngliche uMap-Kartenkonfiguration gehört zu einer anderen Karte")
    umap_layer_addresses(configuration)
    return {"url": url, "response_sha256": hashlib.sha256(content).hexdigest(), "configuration": configuration}


def umap_layer_addresses(configuration):
    properties = configuration["properties"]
    urls = properties.get("urls")
    if not isinstance(urls, dict):
        raise ValueError("Ursprüngliche uMap-Karte enthält keine ursprünglichen Abrufadressen")
    layers, template = properties.get("datalayers"), urls.get("datalayer_view")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 16:
        raise ValueError("Ursprüngliche uMap-Karte benötigt sämtliche begrenzten Datenebenen")
    if not isinstance(template, str) or not re.fullmatch(r"/[a-z]{2}(?:-[a-z]{2})?/datalayer/\{map_id\}/\{pk\}/", template):
        raise ValueError("Ursprüngliche uMap-Karte verwendet einen noch ungeprüften Datenabruf")
    result = []
    for layer in layers:
        if not isinstance(layer, dict) or not isinstance(layer.get("properties", {}), dict):
            raise ValueError("Ursprüngliche uMap-Datenebene besitzt keine vollständige Konfiguration")
        identifier = layer["id"]
        if not isinstance(identifier, str) or str(UUID(identifier)) != identifier or layer.get("properties", {}).get("remoteData"):
            raise ValueError("Ursprüngliche uMap-Datenebene benötigt eine getrennte Übernahme ihrer externen Daten")
        path = template.format(map_id=properties["id"], pk=identifier)
        result.append({"id": identifier, "url": "https://umap.openstreetmap.fr" + path})
    if len({entry["id"] for entry in result}) != len(result):
        raise ValueError("Ursprüngliche uMap-Karte enthält widersprüchliche Datenebenen")
    return result


def umap_layer(content):
    if not 0 < len(content) <= 4 * 1024 * 1024:
        raise ValueError("Ursprüngliche uMap-Datenebene überschreitet ihre Inhaltsgrenze")
    value = json.loads(content)
    if not isinstance(value, dict):
        raise ValueError("Ursprüngliche uMap-Datenebene ist kein Original-GeoJSON")
    features = value.get("features")
    if value.get("type") != "FeatureCollection" or not isinstance(features, list) or len(features) > 2048:
        raise ValueError("Ursprüngliche uMap-Datenebene enthält keine begrenzten Originalobjekte")
    if any(
        not isinstance(entry, dict)
        or entry.get("type") != "Feature"
        or not isinstance(entry.get("properties"), dict)
        or not isinstance(entry.get("geometry"), dict)
        or not umap_geometry_valid(entry["geometry"])
        for entry in features
    ):
        raise ValueError("Ursprüngliche uMap-Datenebene enthält ein unvollständiges Originalobjekt")
    json.dumps(value, allow_nan=False)
    return {"response_sha256": hashlib.sha256(content).hexdigest(), "data": value}


def umap_geometry_valid(geometry):
    kind = geometry.get("type")
    if kind == "GeometryCollection":
        return isinstance(geometry.get("geometries"), list)
    coordinates = geometry.get("coordinates")
    if kind not in {"Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon"} or not isinstance(coordinates, list):
        return False
    if kind != "Point":
        return True
    return (
        len(coordinates) in {2, 3}
        and all(type(value) in {int, float} and math.isfinite(value) for value in coordinates)
        and abs(coordinates[0]) <= 180
        and abs(coordinates[1]) <= 90
    )
