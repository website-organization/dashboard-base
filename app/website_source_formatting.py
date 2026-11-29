from pathlib import PurePosixPath

from app.pipeline_failure_types import round_failures
from app.prepared_text_cache import prepared_text_cache
from app.prepared_text_formatter import prepared_formatter_identity


def managed_source_paths(review):
    cached = prepared_text_cache(review)
    names = set(cached["files"]) if cached else set()
    for field in ["panorama_bindings", "catalog_bindings", "map_bindings", "interaction_bindings"]:
        for entry in review.get(field, []):
            names.update(entry[key] for key in ["module", "path"] if isinstance(entry.get(key), str))
    names.update(
        entry["path"] for entry in review.get("source_downloads", []) if isinstance(entry.get("path"), str) and entry.get("kind") != "HTML_PAGE"
    )
    return names


def format_generated_sources(progress, workspace, repository):
    managed = managed_source_paths(progress.state)
    names = [
        name for name in workspace.inventory() if PurePosixPath(name).suffix in {".html", ".css", ".ts", ".tsx", ".json"} and name not in managed
    ]
    if not names:
        return {"formatted_files": 0, "changed_files": []}
    repository.receive(workspace)
    identity = prepared_formatter_identity(repository)
    before = {name: (workspace.site / name).read_bytes() for name in names}
    failure = None
    try:
        repository.check_command("format", ["just", "format-source", *[f"all_websites/{repository.slug}/{name}" for name in names]])
    except round_failures as error:
        failure = error
    repository.check_scope()
    if prepared_formatter_identity(repository) != identity:
        raise ValueError("Root-Formatter wurde während der Website-Formatierung verändert")
    files = []
    for name in names:
        path = repository.site / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Formatierung benötigt den vollständigen eigenen regulären Website-Stand")
        content = path.read_bytes()
        if content != before[name]:
            files.append({"path": name, "content": content.decode("utf-8")})
    if files:
        workspace.apply({"files": files, "delete": []})
    result = {
        "formatter": identity,
        "formatted_files": len(names),
        "changed_files": [entry["path"] for entry in files],
        "status": "FAILED" if failure else "FORMATTED",
    }
    progress.save(progress.state["stage"], implementation_formatting=result)
    if failure:
        raise failure
    return result
