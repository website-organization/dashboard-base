from app.prepared_text_cache import prepared_text_cache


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
