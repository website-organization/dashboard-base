import hashlib

from app.source_function_inventory import inventory_digest


def component_file_identity(entry):
    digest = hashlib.sha256(entry["content"].encode()).hexdigest() if "content" in entry else entry["source_sha256"]
    return {"path": entry["path"], "sha256": digest, "evidence_sha256": inventory_digest(entry)}


class ComponentHistory:
    def __init__(self, current, prior):
        self.records = []
        self.indices = {}
        for record in prior.get("component_registries", []):
            if inventory_digest(record["files"]) != record["files_sha256"]:
                raise ValueError("Gesicherter Komponentenbestand wurde nach der Planung verändert")
            self.add(record)
        for materials in [prior.get("materials") or {}, current or {}]:
            if "components" not in materials:
                continue
            sha = materials.get("components_sha256")
            files = [component_file_identity(entry) for entry in materials["components"]]
            self.add({"components_sha256": sha, "files_sha256": inventory_digest(files), "files": files})

    def add(self, record):
        digest = record["components_sha256"]
        files = {entry["path"]: entry for entry in record["files"]}
        if len(files) != len(record["files"]) or digest in self.indices and self.indices[digest] != files:
            raise ValueError("Komponentenbestand besitzt widersprüchliche Dateinachweise")
        if digest not in self.indices:
            self.records.append(record)
            self.indices[digest] = files

    def scope(self, materials, paths):
        sha = materials.get("components_sha256")
        entries = {entry["path"]: entry for entry in materials["components"]}
        if paths is None:
            return sha, list(entries.values())
        current = self.indices[sha]
        libraries_used = any(path.startswith("node_modules/") for path in paths)
        for record in self.records:
            registry = self.indices[record["components_sha256"]]
            if not all(registry.get(path) == current[path] for path in paths):
                continue
            vendors = (path for path in registry.keys() | current.keys() if path.startswith("node_modules/"))
            if libraries_used and any(registry.get(path) != current.get(path) for path in vendors):
                continue
            files = [entries[path] if path in paths else identity for path, identity in registry.items()]
            return record["components_sha256"], files
        raise ValueError("Aktueller Komponentenbestand fehlt für die seitenbezogene Planung")
