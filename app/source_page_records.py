from app.build_artifact_files import artifact_manifest, json_artifact


def bind_page_records(build_id, bindings, views=(), document_hashes=None):
    with artifact_manifest(build_id, write=True) as (_, manifest):
        for kind, assignments in (("resources", bindings), ("views", views)):
            records = manifest["records"].setdefault(kind, {})
            existing = list(records.values())
            identifier = max((row["id"] for row in existing), default=0)
            for old, new, position in assignments:
                for entry in existing:
                    if entry["source_sha256"] != old or kind == "views" and entry["page_index"] != 0:
                        continue
                    if kind == "resources" and entry["url"] in (document_hashes or {}) and entry["sha256"] != document_hashes[entry["url"]]:
                        continue
                    value = {**entry, "source_sha256": new}
                    fields = [new, entry.get("resource_key")]
                    if kind == "views":
                        value["page_index"] = position
                        fields = [new, position, entry["width"]]
                    key = json_artifact(fields).decode()
                    if key not in records:
                        identifier += 1
                        records[key] = {**value, "id": identifier}
                    elif any(records[key].get(name) != item for name, item in value.items() if name != "id"):
                        raise ValueError("Unterseiten besitzen widersprüchliche Originalnachweise")
