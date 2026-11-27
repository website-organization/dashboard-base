from app.database import database
from app.probe_protocol import source_result
from app.source_archive_manifest import open_source_archive, source_archive_entries
from app.source_catalog_capture import parsed_catalog_response
from app.source_function_inventory import inventory_digest
from app.source_resource_storage import check_original_storage_limit, store_original_resource
from app.source_umap_archive import umap_snapshot_records, verify_umap_response


def store_source_snapshot(build_id, source, directory):
    if not source_result(source):
        raise ValueError("Originalarchiv benötigt einen vollständigen strukturierten Quellstand")
    root, manifest, manifest_digest = open_source_archive(directory)
    records = manifest["resources"]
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
    verified_states, verified_maps, maps = set(), set(), umap_snapshot_records(source)
    for entry, content in source_archive_entries(root, manifest):
        verified_map = verify_umap_response(maps, entry, content)
        if verified_map:
            verified_maps.add(verified_map)
        matching = [state for state in states if state["response_sha256"] == entry["sha256"] and state["url"] == entry["url"] == entry["final_url"]]
        if matching:
            original = parsed_catalog_response(entry["final_url"], entry["content_type"], content)
            if any(any(state.get(key) != value for key, value in original.items()) for state in matching):
                raise ValueError("Nachgeladener Originalzustand stimmt nicht mit seinen gesicherten Antwortbytes überein")
            verified_states.update(inventory_digest(state) for state in matching)
        store_original_resource(build_id, source_sha256, entry, content)
    if verified_states != {inventory_digest(state) for state in states}:
        raise ValueError("Nachgeladene Originalzustände benötigen ihre vollständige unveränderte Antwortherkunft")
    if set(maps) != verified_maps:
        raise ValueError("Eingebettete Originalkarten und Standortdaten fehlen im unveränderten Quellarchiv")
    check_original_storage_limit(build_id)
    database.session.commit()
    return {
        "version": 1,
        "source_sha256": source_sha256,
        "manifest_sha256": manifest_digest,
        "resources": len(records),
        "resource_keys": sorted(entry["key"] for entry in records),
        "content_dispositions": {entry["key"]: entry["content_disposition"] for entry in records if entry.get("content_disposition")},
        "bytes": manifest["bytes"],
        "status": "CAPTURED_NOT_AUDITED",
    }
