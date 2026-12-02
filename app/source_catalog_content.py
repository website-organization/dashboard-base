from app.source_catalog_products import catalog_group
from app.source_document import SourceDocument
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes
from app.website_validation import SiteValidationError


def catalog_runtime_texts(page):
    values = set()
    for state in page.get("catalog_states", []):
        values.add(state["label"])
        values.update(catalog_group(page, state).values())
    return values


def check_catalog_mounts(workspace, source, bindings, targets=None):
    required = {index: page for index, page in enumerate(source["pages"]) if page.get("catalog_states")}
    if targets is not None:
        if not targets.keys() <= required.keys():
            raise ValueError("Geplante Katalogeinbindung verweist auf keine erfasste Originalfunktion")
        required = {index: page for index, page in required.items() if index in targets}
    if not required:
        return
    relevant = [binding for binding in bindings if targets is None or binding["source_page"] in required]
    selected = {binding["source_page"]: binding for binding in relevant}
    if len(selected) != len(relevant) or set(selected) != set(required):
        raise SiteValidationError({"step": "content", "issues": [{"path": "index.html", "code": "original-catalog-bindings-missing"}]})
    files, routes, issues = workspace.files(text_only=True), page_routes(source), []
    for index, page in required.items():
        binding, path = selected[index], routes[page["url"]]
        if (
            binding["page"] != path
            or binding.get("source_state_sha256") != inventory_digest(page["catalog_states"])
            or binding["module"] not in files
            or any(name not in files for name in binding["files"])
        ):
            issues.append({"path": path, "source_page": index, "code": "original-catalog-binding-changed"})
            continue
        for target in targets[index] if targets is not None else [path]:
            parser = SourceDocument("https://website.invalid/" + target)
            parser.feed(files.get(target, b"").decode("utf-8"))
            parser.close()
            containers = [
                entry
                for entry in parser.document()["interactive_elements"]
                if entry.get("attributes", {}).get("data-source-catalog-root") == binding["prefix"]
            ]
            if len(containers) != 1:
                issues.append({"path": target, "source_page": index, "code": "original-catalog-mount-missing"})
    if issues:
        raise SiteValidationError({"step": "content", "issues": issues})
