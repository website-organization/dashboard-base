from urllib.parse import urldefrag

from app.source_document import SourceDocument
from app.source_preservation import normalized_text
from app.source_routes import page_routes, routed_address
from app.website_validation import SiteValidationError


def check_document_download_information(review, url, path, content, files=None):
    source = review["source"]
    pages = [
        (index, page)
        for index, page in enumerate(source["pages"])
        if url in {urldefrag(address)[0] for address in [page["url"], *page.get("aliases", [])]}
    ]
    if len(pages) != 1:
        raise ValueError("HTML-Export benötigt seine eindeutige vollständig erfasste Originalseite")
    parser = SourceDocument("https://website.invalid/" + path, include_hidden=False)
    parser.feed(content.decode("utf-8"))
    parser.close()
    actual = parser.document()
    visible = normalized_text(" ".join(actual["text"]))
    index, page = pages[0]
    missing = [position for position, value in enumerate(page["text"]) if normalized_text(value) not in visible]
    resources, hashes = {}, {}
    entries = [*review.get("media_plan", []), *review.get("media_library", []), *review.get("source_downloads", [])]
    for entry in entries:
        if not isinstance(entry.get("path"), str) or not isinstance(entry.get("url"), str):
            continue
        addresses = {entry["url"], *entry.get("source_urls", [])}
        resources.setdefault("https://website.invalid/" + entry["path"], set()).update(addresses)
        if isinstance(entry.get("sha256"), str):
            hashes.setdefault(entry["sha256"], set()).update(addresses)
    for target, digest in (files or {}).items():
        resources.setdefault("https://website.invalid/" + target, set()).update(hashes.get(digest, set()))
    links = set()
    for link in actual["links"]:
        address, fragment = urldefrag(link["url"])
        links.add(link["url"])
        links.update(value + ("#" + fragment if fragment else "") for value in resources.get(address, set()))
    routes = page_routes(source)
    missing_links = [position for position, link in enumerate(page["links"]) if routed_address(link["url"], routes) not in links]
    issues = []
    if missing:
        issues.append({"path": path, "code": "original-download-text-missing", "source_page": index, "text_indices": missing[:30]})
    if missing_links:
        issues.append({"path": path, "code": "original-download-link-missing", "source_page": index, "link_indices": missing_links[:30]})
    if issues:
        raise SiteValidationError({"step": "content", "issues": issues})
