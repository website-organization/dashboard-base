from urllib.parse import parse_qs, urldefrag, urlsplit, urlunsplit

from app.agent_files import website_path
from app.source_http import SourceUnavailable
from app.source_link_corrections import original_link_corrections


def page_routes(source):
    routes = {}
    for index, page in enumerate(source["pages"]):
        path = website_path(page["target_path"]) if "target_path" in page else "index.html" if index == 0 else f"pages/page-{index + 1}.html"
        for address in [page["url"], *page.get("aliases", [])]:
            canonical = urldefrag(address)[0]
            if canonical in routes and routes[canonical] != path:
                raise SourceUnavailable("Website-Seiten haben widersprüchliche Weiterleitungen")
            routes[canonical] = path
    for entry in original_link_corrections(source):
        routes[entry["url"]] = routes[entry["target"]]
    return routes


def routed_address(address, routes):
    canonical, fragment = urldefrag(address)
    if canonical not in routes:
        return address
    return urlunsplit(("https", "website.invalid", "/" + routes[canonical], "", fragment))


def session_bound_media_urls(page, form):
    if not isinstance(form.get("action"), str):
        return set()
    action = urlsplit(form["action"])
    if action.path.casefold() != "/nextshopcms/show.asp" or parse_qs(action.query).get("fkt") != ["submit"]:
        return set()
    urls = set()
    for entry in page.get("media", []):
        address = urlsplit(entry["url"])
        same_origin = (address.scheme, address.netloc.casefold()) == (action.scheme, action.netloc.casefold())
        if same_origin and address.path.casefold() == "/nextshopcms/cmsimagetext-zufall.asp":
            urls.add(entry["url"])
    return urls


def session_bound_media(page, form):
    return bool(session_bound_media_urls(page, form))


def unsupported_functions(source):
    for page in source["pages"]:
        for form in page["forms"]:
            action = form.get("action")
            if form.get("requires_session") or not action or urlsplit(action).scheme not in {"http", "https", "mailto"}:
                return True
            if form.get("method") not in {"get", "post"}:
                return True
            if session_bound_media(page, form):
                return True
    return False
