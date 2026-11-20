from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.agent_media import media_endpoint


def linked_source_images(source, originals):
    endpoints = {media_endpoint(address) for address in originals}
    return [
        link["url"]
        for page in source["pages"]
        for link in page.get("links", [])
        if PurePosixPath(urlsplit(link["url"]).path).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".svgz"}
        or media_endpoint(link["url"]) in endpoints
    ]
