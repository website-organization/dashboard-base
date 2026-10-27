from urllib.parse import urldefrag, urlsplit, urlunsplit

from app.source_http import SourceUnavailable


def page_routes(source):
    routes = {}
    for index, page in enumerate(source["pages"]):
        path = "index.html" if index == 0 else f"pages/page-{index + 1}.html"
        for address in [page["url"], *page.get("aliases", [])]:
            canonical = urldefrag(address)[0]
            if canonical in routes and routes[canonical] != path:
                raise SourceUnavailable("Website-Seiten haben widersprüchliche Weiterleitungen")
            routes[canonical] = path
    return routes


def routed_address(address, routes):
    canonical, fragment = urldefrag(address)
    if canonical not in routes:
        return address
    return urlunsplit(("https", "website.invalid", "/" + routes[canonical], "", fragment))


def unsupported_functions(source):
    for page in source["pages"]:
        for form in page["forms"]:
            action = form.get("action")
            if form.get("requires_session") or not action or urlsplit(action).scheme not in {"http", "https", "mailto"}:
                return True
            if form.get("method") not in {"get", "post"}:
                return True
    return False
