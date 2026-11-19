import re
from urllib.parse import urlsplit


def send_source_request(connection, url, path, headers, catalog_request):
    if catalog_request is None:
        connection.request("GET", path, headers=headers)
        return
    target = urlsplit(url)
    if (
        not isinstance(catalog_request, bytes)
        or len(catalog_request) > 128
        or not re.fullmatch(rb'<msg kat_id="[1-9][0-9]{0,5}" lang="[a-z]{2,8}"/>', catalog_request)
        or not target.path.endswith("/anwendungen-produkte.asp")
        or target.query
        or target.fragment
    ):
        raise ValueError("Nur begrenzte originale CMS-Produktabfragen dürfen lesend übertragen werden")
    connection.request("POST", path, body=catalog_request, headers={**headers, "Content-Type": "text/plain;charset=UTF-8"})
