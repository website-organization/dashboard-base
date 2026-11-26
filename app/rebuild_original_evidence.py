def scope_original_evidence(selected, materials, original, page_index):
    source = original or {}
    urls = {entry["url"] for field in ("media", "links") for entry in source.get(field, [])}
    for field in ("original_image_information", "original_download_information"):
        values = [entry for entry in materials.get(field, []) if page_index is None or entry["url"] in urls]
        if values:
            selected[field] = values
        else:
            selected.pop(field, None)
