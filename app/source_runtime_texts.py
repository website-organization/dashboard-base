from app.source_catalog_content import catalog_runtime_texts


def panorama_navigation_texts(page):
    values = set()
    for tour in page.get("panoramas", []):
        scenes = {scene["url"] for scene in tour["scenes"]}
        for entry in tour["navigation"]:
            if entry.get("scene") in scenes and entry.get("url") is None and entry.get("label"):
                values.add(entry["label"])
    return values


def source_runtime_texts(page):
    return catalog_runtime_texts(page) | panorama_navigation_texts(page)
