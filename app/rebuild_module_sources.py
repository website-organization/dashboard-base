def prepared_repository_layout(workspace):
    site = workspace.site.relative_to(workspace.root).as_posix()
    if site != "all_websites/" + workspace.slug:
        raise ValueError("Nachbauplanung benötigt die tatsächliche zugeordnete Website-Struktur im gemeinsamen Repository")
    return {
        "site_root": site,
        "shared_root": "shared",
        "dependency_root": "node_modules",
        "prepared_paths_relative_to": "site_root",
        "component_paths_relative_to": "repository_root",
        "entrypoint_status": "Not generated yet; the plan must specify concrete entry files and integration before generation.",
    }
