import hashlib

from app.agent_files import AgentFileLimitError, website_path, website_text
from app.source_function_inventory import inventory_digest
from app.source_map_collection import map_collection_data
from app.source_map_modules import content_image_paths, map_collection_modules
from app.source_navigation_languages import visitor_interface_language
from app.source_routes import page_routes
from app.source_umap_backup import with_prepared_backup
from app.source_umap_contract import umap_records_valid


def map_binding_files(source, media_library, backups=None):
    files, bindings, routes = {}, [], page_routes(source)
    library = {entry["path"]: entry for entry in media_library}
    for page_index, page in enumerate(source["pages"]):
        maps = page.get("embedded_maps", [])
        if not maps:
            continue
        if not umap_records_valid(page):
            raise ValueError("Originalkartenmodule benötigen vollständig erfasste Originalkarten und ihre Medien")
        language, decision = visitor_interface_language(page)
        for original in maps:
            collection, evidence = map_collection_data(with_prepared_backup(original, backups), media_library, language)
            if decision:
                evidence["changes"].append(decision)
            if page.get("language_evidence"):
                evidence["changes"].append({"kind": "ORIGINAL_LANGUAGE_METADATA_CORRECTED", "evidence": page["language_evidence"]})
            images = {path for point in collection["locations"] for path in content_image_paths(point["content"])}
            images.update(content_image_paths(collection.get("information", [])))
            if any(path not in library or not library[path].get("sha256") for path in images):
                raise ValueError("Originalkartenmodul benötigt seine vollständig vorbereiteten Bilder mit Prüfsumme")
            identity = inventory_digest(
                {
                    "policy": 1,
                    "collection": collection,
                    "images": {path: library[path]["sha256"] for path in sorted(images)},
                    "control": original["control"],
                }
            )
            prefix = "source-map-" + identity[:16]
            contents = map_collection_modules(files, prefix, collection)
            if any(path not in library or not library[path].get("sha256") for path in contents["images"]):
                raise ValueError("Originalkartenmodul benötigt seine vollständig vorbereiteten Bilder mit Prüfsumme")
            paths = sorted(name for name in files if name.startswith(prefix + "/"))
            bindings.append(
                {
                    "source_page": page_index,
                    "control": original["control"],
                    "page": routes[page["url"]],
                    "module": prefix + "/collection.ts",
                    "prefix": prefix,
                    "mount_selector": f'[data-source-map-root="{prefix}"]',
                    "source_sha256": identity,
                    "original_sha256": inventory_digest(original),
                    "files": paths,
                    "file_sha256": {name: hashlib.sha256(files[name].encode()).hexdigest() for name in paths},
                    "media": [library[path] for path in contents["images"]],
                    "locations": len(collection["locations"]),
                    "language": collection["language"],
                    "decisions": evidence["changes"],
                    "complete_function_approval": False,
                }
            )
    for path, content in files.items():
        website_path(path)
        try:
            website_text(content)
        except AgentFileLimitError as error:
            raise AgentFileLimitError(path, error.actual) from None
    return files, bindings


def matches_planned_map(context, source, method):
    original = source.get("original_map")
    if method != "SHARED_LOCATION_COLLECTION":
        return not original or method in {"UNRESOLVED", "ORIGINAL_REMOTE_UMAP"}
    if not original:
        return False
    materials = context["prepared_materials"]
    digest = inventory_digest(original)
    return any(
        binding["control"] == original["control"]
        and binding["original_sha256"] == digest
        and binding["page"] == context["path"]
        and binding["source_page"] == context["page_index"]
        and binding["module"] in binding["files"]
        and set(binding["files"]) == binding["file_sha256"].keys()
        and all(materials["files"].get(name) == binding["file_sha256"][name] for name in binding["files"])
        for binding in materials.get("location_collections", [])
    )
