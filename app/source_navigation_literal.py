import hashlib
import re
from html import unescape
from urllib.parse import urljoin, urlsplit

from app.source_javascript_literals import javascript_data_calls


def original_document_base(page):
    entries = [entry for entry in page["interactive_elements"] if entry["tag"] == "base" and entry["attributes"].get("href")]
    address = urljoin(page["url"], entries[0]["attributes"]["href"]) if entries else page["url"]
    if urlsplit(address).scheme not in {"http", "https"}:
        raise ValueError("Originalnavigation benötigt ihre tatsächlich erfasste öffentliche Dokumentbasis")
    return address


def navigation_literal(page):
    controls = [
        (index, entry)
        for index, entry in enumerate(page["interactive_elements"])
        if "cms4d_fmenu_container" in entry["attributes"].get("class", "").split()
    ]
    if not controls:
        return None
    if len(controls) != 1:
        raise ValueError("Originalnavigation benötigt eine eindeutig zugeordnete vollständige Menüstruktur")
    control, element = controls[0]
    candidates = []
    for index, script in enumerate(page["scripts"]):
        text = script.get("text") or ""
        for data in javascript_data_calls(text, "Cms4d.Nav.Data.AddDOM"):
            if isinstance(data, dict) and data.get("dataid") == element["attributes"].get("data-dataid"):
                candidates.append((index, hashlib.sha256(text.encode()).hexdigest(), data))
    if len(candidates) != 1:
        raise ValueError("Originalnavigation besitzt keine eindeutigen vollständigen gesicherten Initialdaten")
    script, digest, data = candidates[0]
    fields = {"dataid", "baseurl", "lang", "e1", "home_id", "idx", "data"}
    if (
        set(data) != fields
        or not isinstance(data["baseurl"], str)
        or not isinstance(data["lang"], str)
        or not re.fullmatch(r"[a-z]{2,3}", data["lang"])
    ):
        raise ValueError("Originalnavigation besitzt einen fremden oder unvollständigen Sprach- und Datenvertrag")
    columns = data["idx"]
    if not isinstance(columns, dict) or set(columns) != {"pid", "id", "n", "href", "tgt", "ik", "cls", "smap"}:
        raise ValueError("Originalnavigation benötigt ihre vollständige tatsächliche Spaltenzuordnung")
    if any(type(index) is not int for index in columns.values()) or set(columns.values()) != set(range(8)):
        raise ValueError("Originalnavigation besitzt widersprüchliche Spaltenpositionen")
    rows = data["data"]
    if not isinstance(rows, list) or not 2 <= len(rows) <= 1024:
        raise ValueError("Originalnavigation benötigt ihre vollständigen begrenzten Knoten")
    nodes, roots = {}, []
    for position, row in enumerate(rows):
        if not isinstance(row, list) or not 4 <= len(row) <= 8:
            raise ValueError("Originalnavigation enthält eine unvollständige Datenzeile")
        value = {name: row[index] if index < len(row) else None for name, index in columns.items()}
        identifier, parent = value["id"], value["pid"]
        if type(identifier) is not int or type(parent) is not int or identifier in nodes or (position and parent not in nodes):
            raise ValueError("Originalnavigation enthält fehlende Eltern, Zyklen oder doppelte Knoten")
        label = value["n"]
        if not isinstance(label, str) or not 0 < len(label) <= 1000 or value["tgt"] not in {None, "", "_self"}:
            raise ValueError("Originalnavigation enthält einen noch nicht unterstützten ursprünglichen Besucherauftrag")
        label = unescape(re.sub(r"<br\s*/?>", " ", label, flags=re.IGNORECASE)).strip()
        if not label or "<" in label or ">" in label or not isinstance(value["href"], str):
            raise ValueError("Originalnavigation benötigt vollständig lesbare gesicherte Beschriftungen und Ziele")
        address = urljoin(original_document_base(page), unescape(data["baseurl"] + value["href"]))
        if urlsplit(address).scheme not in {"http", "https"}:
            raise ValueError("Originalnavigation enthält ein nicht unterstütztes ursprüngliches Linkverfahren")
        node = {"id": str(identifier), "label": label, "href": address, "children": []}
        nodes[identifier] = node
        if position:
            nodes[parent]["children"].append(node)
        else:
            if parent != -1:
                raise ValueError("Originalnavigation besitzt keine tatsächliche Wurzelgruppe")
            roots.append(node)
    if type(data["e1"]) is not int or data["home_id"] not in nodes:
        raise ValueError("Originalnavigation hat ihre ursprüngliche Seitenkennung oder Startseite nicht vollständig erfasst")
    return {"control": control, "script": script, "script_sha256": digest, "original": data, "entries": roots[0]["children"]}
