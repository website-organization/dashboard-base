from app.source_image_locations import larger_original_url
from app.source_linked_images import linked_source_images
from app.source_routes import session_bound_media_urls


def source_image_urls(source, variants=True):
    urls = {}
    kinds = {"img", "source", "image", "poster", "resource", "background", "css", "panorama-content", "panorama-ui", "map-popup"}
    for page in source["pages"]:
        challenges = {url for form in page.get("forms", []) for url in session_bound_media_urls(page, form)}
        urls.update(dict.fromkeys(item["url"] for item in page.get("media", []) if item.get("kind") in kinds and item["url"] not in challenges))
    urls.update(dict.fromkeys(linked_source_images(source, urls)))
    additional = [address for url in urls if (address := larger_original_url(url))] if variants else []
    return list(dict.fromkeys([*urls, *additional]))
