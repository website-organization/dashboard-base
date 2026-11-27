import hashlib
import json
from urllib.parse import parse_qs, urlsplit

from app.source_umap_document import umap_identity


def umap_exports_enabled(value):
    properties = value["configuration"]["properties"]
    query = parse_qs(urlsplit(value.get("frame_url") or value["url"]).query)
    return query.get("embedControl", [properties.get("embedControl")])[-1] in (True, "true", "null")


def umap_backup_address(value):
    properties = value["configuration"]["properties"]
    template = properties["urls"].get("map_download")
    if not template or not umap_exports_enabled(value):
        return None
    identifier = umap_identity(value["url"])
    if template != "/map/{map_id}/download/" or identifier != properties["id"] or identifier is None:
        raise ValueError("Ursprüngliche Kartensicherung benötigt den belegten Download der eigenen Karte")
    return f"https://umap.openstreetmap.fr/map/{identifier}/download/"


def umap_backup_record(value, content):
    address = umap_backup_address(value)
    if not address or not 0 < len(content) <= 4 * 1024 * 1024:
        raise ValueError("Ursprüngliche Kartensicherung benötigt ein begrenztes vollständiges Originaldokument")
    text = content.decode("utf-8")
    document = json.loads(text)
    if not isinstance(document, dict) or document.get("type") != "umap" or not isinstance(document.get("properties"), dict):
        raise ValueError("Ursprüngliche Kartensicherung enthält kein vollständiges uMap-Dokument")
    uri = document.get("uri")
    if not isinstance(uri, str) or umap_identity(uri.replace("http://", "https://", 1)) != umap_identity(value["url"]):
        raise ValueError("Ursprüngliche Kartensicherung gehört zu einer anderen Karte")
    if document.get("geometry") != value["configuration"]["geometry"]:
        raise ValueError("Ursprüngliche Kartensicherung besitzt einen anderen Kartenausschnitt")
    if any(value["configuration"]["properties"].get(key) != expected for key, expected in document["properties"].items()):
        raise ValueError("Ursprüngliche Kartensicherung besitzt abweichende Karteneinstellungen")
    layers = document.get("layers")
    if not isinstance(layers, list) or len(layers) != len(value["layers"]):
        raise ValueError("Ursprüngliche Kartensicherung enthält andere Datenebenen")
    for layer, expected in zip(layers, value["layers"], strict=True):
        if not isinstance(layer, dict) or layer.get("type") != "FeatureCollection" or layer.get("features") != expected["data"]["features"]:
            raise ValueError("Ursprüngliche Kartensicherung enthält abweichende Standortdaten")
        if "_umap_options" in layer and layer["_umap_options"] != expected["data"].get("_umap_options"):
            raise ValueError("Ursprüngliche Kartensicherung besitzt abweichende Ebeneneinstellungen")
    return {"url": address, "response_sha256": hashlib.sha256(content).hexdigest(), "text": text}


def with_prepared_backup(original, backups):
    if not backups or "backup" in original or not (address := umap_backup_address(original)) or address not in backups:
        return original
    record = backups[address]
    if record != umap_backup_record(original, record["text"].encode("utf-8")):
        raise ValueError("Gesicherter ursprünglicher Kartendownload hat sich verändert")
    return {**original, "backup": record}


def prepare_missing_umap_backups(progress):
    from app.source_download_archive import archived_original_response

    backups = dict(progress.state.get("umap_backups", {}))
    for page in progress.state["source"]["pages"]:
        for original in page.get("embedded_maps", []):
            if "backup" in original or not (address := umap_backup_address(original)) or address in backups:
                continue
            progress.verify()
            response = archived_original_response(progress, address)
            if response is None or response.final_url != address:
                raise ValueError("Ursprüngliche Kartensicherung fehlt unter ihrer unveränderten Adresse im Erfassungsarchiv")
            backups[address] = umap_backup_record(original, response.content)
            progress.save(progress.state["stage"], umap_backups=dict(backups))
    return backups
