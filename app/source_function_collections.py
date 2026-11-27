import hashlib

from app.function_collection_protocol import requested_function_collections
from app.function_contract_cache import cached_function_contracts
from app.function_contract_failure import contract_failure
from app.source_function_inventory import inventory_digest
from app.source_map_bindings import map_binding_files
from app.source_map_collection import map_collection_data
from app.source_map_markup import map_content_text
from app.source_umap_backup import with_prepared_backup


def collection_nodes(nodes, kind):
    return [entry for node in nodes for entry in [*([node] if node["kind"] == kind else []), *collection_nodes(node.get("children", []), kind)]]


def source_function_collections(review, plan, page, findings=None):
    cached = cached_function_contracts(review, plan, page, "collections")
    if cached is not None:
        return cached
    required = requested_function_collections(plan, page)
    if not required:
        return []
    original = review["source"]["pages"][page["source_page"]]
    library = review.get("media_library", [])
    media = {entry["path"]: entry for entry in library}
    _, current = map_binding_files({"pages": [original]}, library, review.get("umap_backups"))
    bindings = {entry["control"]: entry for entry in review.get("map_bindings", []) if entry["source_page"] == page["source_page"]}
    expected = {entry["control"]: entry for entry in current}
    result = []
    for identifier, selection in required.items():
        try:
            control = int(identifier.rsplit("control", 1)[1])
            binding, actual = bindings.get(control), expected.get(control)
            if (
                not binding
                or not actual
                or binding["source_sha256"] != actual["source_sha256"]
                or binding["original_sha256"] != actual["original_sha256"]
                or binding["page"] != page["path"]
                or selection["selector"] != binding["mount_selector"]
            ):
                raise ValueError("Standortkartenprüfung benötigt ihre aktuellen vollständigen Originaldaten und gebundenen eigenen Module")
            source = next(entry for entry in original["embedded_maps"] if entry["control"] == control)
            prepared = with_prepared_backup(source, review.get("umap_backups"))
            collection, _ = map_collection_data(prepared, library, actual["language"])
            entries = []
            members = {layer["id"]: [] for layer in collection["layers"]}
            for point in collection["locations"]:
                members[point["layer"]].append(point["id"])
                images = [
                    {"sha256": media[image["url"]]["sha256"], "width": image["width"], "height": image["height"], "alt": image["description"]}
                    for image in collection_nodes(point["content"], "image")
                ]
                entries.append(
                    {
                        **{key: point[key] for key in ["id", "name", "latitude", "longitude", "color"]},
                        "source_sha256": inventory_digest(point["original"]),
                        "text": map_content_text(point["content"]),
                        "images": images,
                        "links": [node["href"] for node in collection_nodes(point["content"], "element") if node["tag"] == "a"],
                        "tooltips": [node["title"] for node in collection_nodes(point["content"], "element") if "title" in node],
                    }
                )
            contract = {
                "id": identifier,
                **selection,
                "source_sha256": inventory_digest(source),
                "print_policy": 1,
                "language": collection["language"],
                "title": collection["title"],
                "entries": entries,
                "layers": [{**layer, "members": members[layer["id"]]} for layer in collection["layers"]],
                "backgrounds": [{key: entry[key] for key in ["id", "name", "template"]} for entry in collection["backgrounds"]],
            }
            if collection.get("dataExport"):
                if "originalBackup" in collection:
                    contract["backup_sha256"] = prepared["backup"]["response_sha256"]
                contract["export_points"] = [
                    {
                        "name_sha256": hashlib.sha256(point["original"]["properties"]["name"].encode()).hexdigest(),
                        "description_sha256": hashlib.sha256((point["original"]["properties"].get("description") or "").encode()).hexdigest(),
                        "elevation": next(iter(point["original"]["geometry"]["coordinates"][2:]), None),
                    }
                    for point in collection["locations"]
                ]
            result.append({**contract, "contract_sha256": inventory_digest(contract)})
        except (ValueError, KeyError, TypeError, OSError) as error:
            contract_failure(findings, page, "collections", identifier, error)

    return result
