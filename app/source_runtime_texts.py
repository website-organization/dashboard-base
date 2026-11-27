from app.source_catalog_content import catalog_runtime_texts
from app.source_panorama_loading import panorama_loading_texts


def panorama_navigation_texts(page):
    values = set()
    for tour in page.get("panoramas", []):
        scenes = {scene["url"] for scene in tour["scenes"]}
        for entry in tour["navigation"]:
            if entry.get("scene") in scenes and entry.get("url") is None and entry.get("label"):
                values.add(entry["label"])
    return values


def source_runtime_texts(page):
    return catalog_runtime_texts(page) | panorama_runtime_texts(page) | set(page.get("observed_state_texts", []))


def panorama_runtime_texts(page):
    return panorama_navigation_texts(page) | panorama_loading_texts(page)
