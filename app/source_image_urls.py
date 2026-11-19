from urllib.parse import urlsplit

from app.source_image_locations import larger_original_url
from app.source_image_variants import linked_source_images


def source_image_urls(source, variants=True):
    urls = dict.fromkeys(
        item["url"]
        for page in source["pages"]
        for item in page.get("media", [])
        if item.get("kind") in {"img", "source", "image", "poster", "resource", "background", "panorama-content", "map-popup"}
        and urlsplit(item["url"]).path.casefold() != "/nextshopcms/cmsimagetext-zufall.asp"
    )
    urls.update(dict.fromkeys(linked_source_images(source, urls)))
    additional = [address for url in urls if (address := larger_original_url(url))] if variants else []
    return list(dict.fromkeys([*urls, *additional]))
