from urllib.parse import urldefrag

from app.media_process import MediaUnavailable


def source_download_urls(source):
    result = {}
    for page in source["pages"]:
        for element in page.get("interactive_elements", []):
            attributes = element.get("attributes", {})
            if element["tag"] != "a" or "download" not in attributes:
                continue
            address = attributes.get("href")
            if not isinstance(address, str) or not address:
                raise MediaUnavailable("Originaldownload besitzt kein eindeutig erfasstes Linkziel")
            result[urldefrag(address)[0]] = None
    return list(result)
