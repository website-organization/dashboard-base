import json
import re
from collections import Counter
from urllib.parse import urldefrag

from app.source_umap_assets import embedded_map_assets, map_popup_media
from app.source_umap_backup import umap_backup_record
from app.source_umap_capture import umap_controls
from app.source_umap_document import umap_identity, umap_layer, umap_layer_addresses


def reference_membership(values):
    if not isinstance(values, list):
        raise ValueError("Original-Kartenreferenzen benötigen eine vollständige Liste")
    return Counter(json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False) for value in values)


def umap_records_valid(page):
    if "embedded_maps" not in page:
        return True
    records = page["embedded_maps"]
    if not isinstance(records, list) or not 1 <= len(records) <= 8:
        return False
    required = dict(umap_controls(page))
    if len(records) != len(required):
        return False
    for entry in records:
        if not isinstance(entry, dict) or set(entry) - {"backup"} != {"control", "url", "frame_url", "response_sha256", "configuration", "layers"}:
            return False
        if type(entry["control"]) is not int or entry["frame_url"] != required.pop(entry["control"], None):
            return False
        if entry["url"] != urldefrag(entry["frame_url"])[0]:
            return False
        if not isinstance(entry["response_sha256"], str) or not re.fullmatch("[a-f0-9]{64}", entry["response_sha256"]):
            return False
        try:
            configuration = entry["configuration"]
            if configuration["type"] != "Feature" or type(configuration["properties"]["id"]) is not int:
                return False
            if configuration["properties"]["id"] != umap_identity(entry["url"]):
                return False
            json.dumps(configuration, allow_nan=False)
            if "backup" in entry and entry["backup"] != umap_backup_record(entry, entry["backup"]["text"].encode("utf-8")):
                return False
            addresses = umap_layer_addresses(configuration)
            if len(entry["layers"]) != len(addresses):
                return False
            for layer, address in zip(entry["layers"], addresses, strict=True):
                if set(layer) != {"id", "url", "response_sha256", "data"} or any(layer[key] != address[key] for key in ["id", "url"]):
                    return False
                if not isinstance(layer["response_sha256"], str) or not re.fullmatch("[a-f0-9]{64}", layer["response_sha256"]):
                    return False
                if layer["data"].get("type") != "FeatureCollection" or not isinstance(layer["data"].get("features"), list):
                    return False
                umap_layer(json.dumps(layer["data"], allow_nan=False).encode())
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return False
    try:
        assets = embedded_map_assets(records)
        if reference_membership(page.get("embedded_map_assets", [])) != reference_membership(assets):
            return False
        images = [entry for entry in page.get("media", []) if entry.get("kind") == "map-popup"]
        if reference_membership(images) != reference_membership(map_popup_media(assets)):
            return False
    except (ValueError, TypeError, KeyError, AttributeError):
        return False
    return not required


def missing_umap_maps(source):
    missing = [
        {"page": index, "control": control, "url": url}
        for index, page in enumerate(source["pages"])
        for control, url in umap_controls(page)
        if not umap_records_valid(page) or not any(entry["control"] == control for entry in page.get("embedded_maps", []))
    ]
    captured = {urldefrag(url)[0] for page in source["pages"] for url in [page["url"], *page.get("aliases", [])]}
    missing.extend(
        {"page": index, "control": entry["control"], "url": entry["url"], "reason": "Eingebetteter Inhalt im ursprünglichen Karten-Popup fehlt."}
        for index, page in enumerate(source["pages"])
        for entry in page.get("embedded_map_assets", [])
        if entry["kind"] == "FRAME" and urldefrag(entry["url"])[0] not in captured
    )
    return missing
