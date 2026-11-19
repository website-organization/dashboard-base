from urllib.parse import urldefrag, urlsplit

from app.media_process import MediaUnavailable


def source_download_control(element):
    attributes = element.get("attributes", {})
    address = attributes.get("href")
    pdf = isinstance(address, str) and urlsplit(address).path.casefold().endswith(".pdf")
    return element.get("tag") == "a" and ("download" in attributes or pdf)


def source_download_urls(source):
    result = {}
    for page in source["pages"]:
        for entry in page.get("embedded_map_assets", []):
            if entry["kind"] == "DOWNLOAD":
                result[urldefrag(entry["url"])[0]] = None
        for element in page.get("interactive_elements", []):
            attributes = element.get("attributes", {})
            if element["tag"] != "a" or "download" not in attributes:
                continue
            address = attributes.get("href")
            if not isinstance(address, str) or not address:
                raise MediaUnavailable("Originaldownload besitzt kein eindeutig erfasstes Linkziel")
            result[urldefrag(address)[0]] = None
        for link in page.get("links", []):
            address = link["url"]
            if urlsplit(address).path.casefold().endswith(".pdf"):
                result[urldefrag(address)[0]] = None
    return list(result)
