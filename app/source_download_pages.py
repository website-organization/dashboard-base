from urllib.parse import urldefrag


def exported_html_page(state, page):
    addresses = {urldefrag(url)[0] for url in [page["url"], *page.get("aliases", [])]}
    return any(entry.get("kind") == "HTML_PAGE" and entry.get("url") in addresses for entry in state.get("source_downloads", []))
