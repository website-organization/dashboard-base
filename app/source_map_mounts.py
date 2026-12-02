import hashlib

from app.source_document import SourceDocument
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes
from app.website_validation import SiteValidationError


def check_map_mounts(workspace, source, bindings, targets=None):
    required = {(index, entry["control"]): entry for index, page in enumerate(source["pages"]) for entry in page.get("embedded_maps", [])}
    if targets is not None:
        if not targets.keys() <= required.keys():
            raise ValueError("Geplante Karteneinbindung verweist auf keine erfasste Originalfunktion")
        required = {key: value for key, value in required.items() if key in targets}
    if not required:
        return
    relevant = [entry for entry in bindings if targets is None or (entry["source_page"], entry["control"]) in required]
    selected = {(entry["source_page"], entry["control"]): entry for entry in relevant}
    if len(selected) != len(relevant) or set(selected) != set(required):
        raise SiteValidationError({"step": "content", "issues": [{"path": "index.html", "code": "original-map-bindings-missing"}]})
    files, routes, issues = workspace.files(text_only=True), page_routes(source), []
    for key, original in required.items():
        index, _ = key
        binding, path = selected[key], routes[source["pages"][index]["url"]]
        hashes = binding.get("file_sha256", {})
        if (
            binding["page"] != path
            or binding.get("original_sha256") != inventory_digest(original)
            or binding["module"] not in files
            or set(binding["files"]) != set(hashes)
            or any(name not in files or hashlib.sha256(files[name]).hexdigest() != digest for name, digest in hashes.items())
        ):
            issues.append({"path": path, "source_page": index, "code": "original-map-binding-changed"})
            continue
        for target in targets[key] if targets is not None else [path]:
            parser = SourceDocument("https://website.invalid/" + target, include_hidden=False)
            parser.feed(files.get(target, b"").decode("utf-8"))
            parser.close()
            mounts = [
                entry
                for entry in parser.document()["interactive_elements"]
                if entry.get("attributes", {}).get("data-source-map-root") == binding["prefix"]
            ]
            if len(mounts) != 1:
                issues.append({"path": target, "source_page": index, "code": "original-map-mount-missing"})
    if issues:
        raise SiteValidationError({"step": "content", "issues": issues})
