from urllib.parse import urldefrag, urlsplit

from app.download_formats import file_types
from app.media_process import MediaUnavailable


def source_download_control(element):
    attributes = element.get("attributes", {})
    address = attributes.get("href")
    downloadable = isinstance(address, str) and any(urlsplit(address).path.casefold().endswith(ext) for ext in {".pdf", *file_types})
    return element.get("tag") == "a" and ("download" in attributes or attributes.get("data-original-download") == "true" or downloadable)


def source_download_urls(source):
    result = {}
    for page in source["pages"]:
        for entry in page.get("embedded_map_assets", []):
            if entry["kind"] == "DOWNLOAD":
                result[urldefrag(entry["url"])[0]] = None
        for element in page.get("interactive_elements", []):
            attributes = element.get("attributes", {})
            if not source_download_control(element):
                continue
            address = attributes.get("href")
            if not isinstance(address, str) or not address:
                raise MediaUnavailable("Originaldownload besitzt kein eindeutig erfasstes Linkziel")
            result[urldefrag(address)[0]] = None
        for link in page.get("links", []):
            address = link["url"]
            if link.get("download") or any(urlsplit(address).path.casefold().endswith(ext) for ext in {".pdf", *file_types}):
                result[urldefrag(address)[0]] = None
    return list(result)
