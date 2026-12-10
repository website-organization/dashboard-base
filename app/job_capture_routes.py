from urllib.parse import urldefrag


def capture_display_routes(source):
    routes = {}
    for index, page in enumerate(source["pages"]):
        canonical = urldefrag(page["url"])[0]
        routes.setdefault(canonical, page.get("target_path") or ("index.html" if index == 0 else f"pages/page-{index + 1}.html"))
    for page in source["pages"]:
        path = routes[urldefrag(page["url"])[0]]
        for alias in page.get("aliases", []):
            routes.setdefault(urldefrag(alias)[0], path)
    return {**routes, **{page["url"]: routes[urldefrag(page["url"])[0]] for page in source["pages"]}}
