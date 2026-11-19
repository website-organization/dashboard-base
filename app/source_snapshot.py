import hashlib
import json
import os
import re
import stat

from sqlalchemy import func, select

from app.database import database
from app.models import WebsiteSourceResource
from app.probe_protocol import source_result
from app.source_capture_archive import capture_count_limit, capture_limit, private_capture_directory
from app.source_catalog_capture import parsed_catalog_response
from app.source_function_inventory import inventory_digest


def private_snapshot_file(path, maximum):
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077 or metadata.st_size > maximum:
        raise ValueError("Originalbestand benötigt begrenzte geschützte eigene Dateien")
    return path.read_bytes()


def store_source_snapshot(build_id, source, directory):
    if not source_result(source):
        raise ValueError("Originalarchiv benötigt einen vollständigen strukturierten Quellstand")
    root = private_capture_directory(directory)
    manifest_bytes = private_snapshot_file(root / "index.json", 16 * 1024 * 1024)
    manifest = json.loads(manifest_bytes)
    if set(manifest) != {"version", "bytes", "resources"} or type(manifest["version"]) is not int or manifest["version"] != 1:
        raise ValueError("Originalbestand besitzt keinen gültigen Sicherungsindex")
    records = manifest["resources"]
    if not isinstance(records, list) or not 1 <= len(records) <= capture_count_limit:
        raise ValueError("Originalbestand benötigt eine begrenzte vollständige Ressourcenmenge")
    documents = {page.get("document_sha256") for page in source["pages"]}
    archived = {
        entry.get("sha256")
        for entry in records
        if isinstance(entry, dict)
        and isinstance(entry.get("content_type"), str)
        and entry["content_type"].partition(";")[0].strip().casefold() == "text/html"
    }
    if None in documents or not documents <= archived:
        raise ValueError("Mindestens ein eingelesenes Originaldokument fehlt im unveränderten Quellarchiv")
    states = [state for page in source["pages"] for state in page.get("catalog_states", [])]
    if not {state["response_sha256"] for state in states} <= archived:
        raise ValueError("Nachgeladene Originalzustände fehlen im unveränderten Quellarchiv")
    source_sha256 = inventory_digest(source)
    known, verified_states, total = set(), set(), 0
    for entry in records:
        fields = {"url", "final_url", "sha256", "key", "bytes", "content_type"}
        if not isinstance(entry, dict) or set(entry) != fields:
            raise ValueError("Originalressource besitzt unvollständige Herkunftsdaten")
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
        matching = [state for state in states if state["response_sha256"] == entry["sha256"] and state["url"] == entry["url"] == entry["final_url"]]
        if matching:
            original = parsed_catalog_response(entry["final_url"], entry["content_type"], content)
            if any(any(state.get(key) != value for key, value in original.items()) for state in matching):
                raise ValueError("Nachgeladener Originalzustand stimmt nicht mit seinen gesicherten Antwortbytes überein")
            verified_states.update(inventory_digest(state) for state in matching)
        total += len(content)
        if total > capture_limit:
            raise ValueError("Gesicherter Originalbestand überschreitet seine Gesamtgrenze")
        saved = database.session.scalar(
            select(WebsiteSourceResource).where(
                WebsiteSourceResource.build_id == build_id,
                WebsiteSourceResource.source_sha256 == source_sha256,
                WebsiteSourceResource.resource_key == entry["key"],
            )
        )
        if saved:
            if (saved.sha256, saved.content, saved.size, saved.content_type) != (entry["sha256"], content, entry["bytes"], entry["content_type"]):
                raise ValueError("Persistente Originalantwort wurde nach ihrer Sicherung verändert")
        else:
            database.session.add(
                WebsiteSourceResource(
                    build_id=build_id,
                    source_sha256=source_sha256,
                    resource_key=entry["key"],
                    url=entry["url"],
                    final_url=entry["final_url"],
                    content_type=entry["content_type"],
                    sha256=entry["sha256"],
                    size=entry["bytes"],
                    content=content,
                )
            )
    if type(manifest["bytes"]) is not int or manifest["bytes"] != total:
        raise ValueError("Originalbestand besitzt eine widersprüchliche Gesamtgröße")
    if verified_states != {inventory_digest(state) for state in states}:
        raise ValueError("Nachgeladene Originalzustände benötigen ihre vollständige unveränderte Antwortherkunft")
    database.session.flush()
    stored = database.session.scalar(select(func.coalesce(func.sum(WebsiteSourceResource.size), 0)).where(WebsiteSourceResource.build_id == build_id))
    if stored > capture_limit:
        raise ValueError("Persistente Originalstände überschreiten gemeinsam die Auftragsgrenze")
    database.session.commit()
    return {
        "version": 1,
        "source_sha256": source_sha256,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "resources": len(records),
        "bytes": total,
        "status": "CAPTURED_NOT_AUDITED",
    }
