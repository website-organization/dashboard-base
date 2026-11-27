import hashlib
import json
import os
import re
import stat

from app.source_capture_archive import capture_count_limit, capture_limit, private_capture_directory
from app.source_function_inventory import inventory_digest


def private_snapshot_file(path, maximum):
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077 or metadata.st_size > maximum:
        raise ValueError("Originalbestand benötigt begrenzte geschützte eigene Dateien")
    return path.read_bytes()


def open_source_archive(directory):
    root = private_capture_directory(directory)
    content = private_snapshot_file(root / "index.json", 16 * 1024 * 1024)
    manifest = json.loads(content)
    if not isinstance(manifest, dict) or set(manifest) != {"version", "bytes", "resources"}:
        raise ValueError("Originalbestand besitzt keinen gültigen Sicherungsindex")
    if type(manifest["version"]) is not int or manifest["version"] != 1:
        raise ValueError("Originalbestand besitzt keinen gültigen Sicherungsindex")
    if not isinstance(manifest["resources"], list) or not 1 <= len(manifest["resources"]) <= capture_count_limit:
        raise ValueError("Originalbestand benötigt eine begrenzte vollständige Ressourcenmenge")
    if type(manifest["bytes"]) is not int or not 0 <= manifest["bytes"] <= capture_limit:
        raise ValueError("Originalbestand besitzt eine widersprüchliche Gesamtgröße")
    return root, manifest, hashlib.sha256(content).hexdigest()


def source_archive_entries(root, manifest):
    known, total = set(), 0
    for entry in manifest["resources"]:
        if not isinstance(entry, dict) or not {"url", "final_url", "sha256", "key", "bytes", "content_type"} <= set(entry) <= {
            "url",
            "final_url",
            "sha256",
            "key",
            "bytes",
            "content_type",
            "content_disposition",
        }:
            raise ValueError("Originalressource besitzt unvollständige Herkunftsdaten")
        if not isinstance(entry.get("content_disposition", ""), str) or len(entry.get("content_disposition", "")) > 4096:
            raise ValueError("Originalressource besitzt keinen begrenzten Download-Dateinamen")
        for name in ["sha256", "key"]:
            if not isinstance(entry[name], str) or not re.fullmatch(r"[a-f0-9]{64}", entry[name]):
                raise ValueError("Originalressource besitzt keine eindeutige Prüfsumme")
        for name in ["url", "final_url"]:
            if not isinstance(entry[name], str) or not 1 <= len(entry[name]) <= 4096:
                raise ValueError("Originalressource benötigt begrenzte Quelladressen")
        if not isinstance(entry["content_type"], str) or len(entry["content_type"]) > 256:
            raise ValueError("Originalressource besitzt keinen begrenzten Inhaltstyp")
        if type(entry["bytes"]) is not int or not 0 <= entry["bytes"] <= 20 * 1024 * 1024:
            raise ValueError("Originalressource überschreitet ihre Dateigrenze")
        identity = {name: entry[name] for name in ["url", "final_url", "sha256"]}
        if inventory_digest(identity) != entry["key"] or entry["key"] in known:
            raise ValueError("Originalressource besitzt eine widersprüchliche Herkunftskennung")
        known.add(entry["key"])
        content = private_snapshot_file(root / (entry["sha256"] + ".body"), 20 * 1024 * 1024)
        if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("Gesicherte Originalantwort stimmt nicht mit ihrem Herkunftsnachweis überein")
        total += len(content)
        if total > capture_limit:
            raise ValueError("Gesicherter Originalbestand überschreitet seine Gesamtgrenze")
        yield entry, content
    if manifest["bytes"] != total:
        raise ValueError("Originalbestand besitzt eine widersprüchliche Gesamtgröße")
