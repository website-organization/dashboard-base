def check_file_scope(review, files, name):
    if name in {"capture", "planning"}:
        return []
    if name in {"formatting", "lint"}:
        return [entry for entry in files if "content" in entry]
    if name == "implementation":
        return [{"path": entry["path"], "bytes": entry.get("bytes", len(entry.get("content", "").encode()))} for entry in files]
    if name == "media":
        paths = {entry["path"] for entry in review.get("media_plan", [])}
        return [entry for entry in files if entry["path"] in paths]
    if name in {"content", "static_media_references"}:
        suffixes = (".html",) if name == "content" else (".html", ".svg", ".css")
        paths = {entry["path"] for entry in review.get("source_downloads", [])}
        paths.update(entry["path"] for entry in review.get("media_plan", []))
        return [
            entry if entry["path"].endswith(suffixes) or name == "content" and entry["path"] in paths else {"path": entry["path"]} for entry in files
        ]
    return files


def check_context_fields(name):
    fields = {
        "capture": (
            "source",
            "original_snapshot",
            "original_audit",
            "original_resources",
            "update_source",
            "update_reference_tree",
            "update_interaction_capture",
            "capture_program",
            "form_backend_id",
            "form_backend_snapshot",
        ),
        "planning": ("source", "rebuild_plan", "update_plan", "original_catalogue", "form_backend_id", "form_backend_snapshot"),
        "implementation": ("source", "rebuild_plan", "form_backend_id", "catalog_bindings", "map_bindings", "interaction_bindings"),
        "formatting": ("prepared_text_formatting", "panorama_bindings", "catalog_bindings", "map_bindings", "interaction_bindings"),
        "lint": (),
        "technical_cleanup": ("technical_cleanup",),
        "static_media_references": (),
        "media": ("source", "update_source", "rebuild_plan", "media_plan", "source_downloads", "cached_resources", "response"),
        "content": (
            "source",
            "rebuild_plan",
            "update_source",
            "update_plan",
            "media_plan",
            "source_downloads",
            "catalog_bindings",
            "map_bindings",
            "interaction_bindings",
            "generated_page_ownership",
            "source_image_recoveries",
            "cached_resources",
            "form_backend_id",
            "form_backend_snapshot",
        ),
    }
    return fields.get(
        name, ("source", "rebuild_plan", "update_plan", "media_plan", "media_library", "source_downloads", "catalog_bindings", "map_bindings")
    )
