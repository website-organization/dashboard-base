from email.message import Message
from functools import partial
from urllib.parse import urldefrag, urlsplit
import hashlib
import json
import re
import time

from app.source_capture_checkpoint import checkpoint_pages, finish_capture
from app.source_catalog_capture import collect_catalog
from app.source_cookies import RedirectCookies
from app.source_document import SourceDocument
from app.source_embeds import embedded_document_addresses
from app.source_http import SourceHttpError, SourceNotHtml, SourceUnavailable, fetch_public
from app.source_limits import maximum_source_bytes, maximum_source_pages, maximum_source_requests
from app.source_panorama import collect_panorama
from app.source_reader import SourceReader
from app.source_scripts import collect_scripts
from app.source_styles import collect_styles
from app.source_umap_capture import collect_umap


def source_document(url, timeout=20):
    cookies = RedirectCookies()
    final, content_type, content = fetch_public(url, timeout=timeout, html_only=True, redirect_cookies=cookies)
    message = Message()
    message["Content-Type"] = content_type
    if message.get_content_type() != "text/html":
        raise SourceUnavailable("HTML-Website erforderlich")
    declared = re.search(rb"<meta[^>]+charset\s*=\s*[\x22\x27]?([A-Za-z0-9_-]+)", content[:8192], re.IGNORECASE)
    encoding = message.get_content_charset() or (declared.group(1).decode("ascii") if declared else "utf-8")
    try:
        text = content.decode(encoding)
        parser = SourceDocument(final, identity_url=cookies.variant_url)
        parser.feed(text)
        parser.close()
        result = parser.document()
        result["document_sha256"] = hashlib.sha256(content).hexdigest()
        json.dumps(result, ensure_ascii=False).encode("utf-8")
    except (UnicodeError, LookupError, ValueError):
        raise SourceUnavailable("Website-Inhalt ist nicht als Text lesbar") from None
    if not result["text"]:
        raise SourceUnavailable("Website enthält keine direkt lesbaren Inhalte")
    return result


def collect_source(url, parallel=False, previous=None, archive_directory=None):
    deadline = time.monotonic() + 110
    with SourceReader(source_document, deadline, parallel) as reader:
        return collect_pages(url, reader, deadline, previous, archive_directory)


def collect_pages(url, reader, deadline, previous=None, archive_directory=None):
    pages = list((previous or {}).get("pages", []))
    pending = list((previous or {}).get("capture_pending", [url]))
    collected = {page["url"] for page in pages}
    requested = {*collected, *pending}
    origin, stylesheets, scripts, documents = urlsplit(pages[0]["url"]) if pages else None, {}, {}, {}
    for page in pages:
        semantic = {key: value for key, value in page.items() if key not in {"url", "document_sha256", "aliases"}}
        documents[hashlib.sha256(json.dumps(semantic, sort_keys=True).encode()).hexdigest()] = page
    panoramas, catalogs, maps = {}, {}, {}
    unavailable_pages = []
    for address in pending:
        reader.submit(address)

    checkpoint = partial(checkpoint_pages, archive_directory, pages, pending, unavailable_pages)
    while pending:
        if len(pages) >= maximum_source_pages or time.monotonic() > deadline:
            checkpoint(findings=["Website-Umfang oder Einlesezeit überschritten"])
            break
        requested_url = pending.pop(0)
        checkpoint([requested_url])
        try:
            page = reader.read(requested_url)
        except SourceHttpError as error:
            if not pages:
                raise
            if error.status not in {404, 410}:
                pending.insert(0, requested_url)
                checkpoint(findings=[str(error)])
                break
            unavailable_pages.append({"url": requested_url, "status": error.status})
            continue
        except SourceNotHtml:
            if not pages:
                raise
            continue
        target = urlsplit(page["url"])
        if origin is None:
            origin = target
        if (target.scheme, target.hostname, target.port) != (origin.scheme, origin.hostname, origin.port):
            raise SourceUnavailable("Verknüpfte Seite verlässt die freigegebene Website")
        canonical = urldefrag(page["url"])[0]
        semantic = {key: value for key, value in page.items() if key not in {"url", "document_sha256", "aliases"}}
        fingerprint = hashlib.sha256(json.dumps(semantic, sort_keys=True).encode()).hexdigest()
        if fingerprint in documents:
            existing = documents[fingerprint]
            existing["aliases"] = sorted(set([*existing["aliases"], canonical, urldefrag(requested_url)[0]]))
            collected.add(canonical)
            continue
        if canonical in collected:
            canonical = urldefrag(requested_url)[0]
            if canonical in collected:
                raise SourceUnavailable("Website-Adresse liefert widersprüchliche Seitenvarianten")
            page["url"] = canonical
        page["aliases"] = [urldefrag(requested_url)[0]]
        try:
            collect_styles(page, deadline, stylesheets)
            collect_scripts(page, deadline, scripts)
            collect_panorama(page, deadline, scripts, panoramas)
            collect_catalog(page, deadline, scripts, catalogs, parallel=reader.executor is not None)
            collect_umap(page, deadline, maps)
        except (SourceUnavailable, ValueError) as error:
            pending.insert(0, requested_url)
            checkpoint(findings=[str(error)])
            if not pages:
                raise
            break
        collected.add(canonical)
        pages.append(page)
        documents[fingerprint] = page
        links = [*page["links"], *({"url": address} for address in embedded_document_addresses(page))]
        links.extend(link for state in page.get("catalog_states", []) for link in state["links"])
        for link in links:
            address = urldefrag(link["url"])[0]
            parsed = urlsplit(address)
            extension = parsed.path.rsplit("/", 1)[-1].rsplit(".", 1)
            if parsed.scheme not in {"http", "https"} or (parsed.hostname, parsed.port) != (origin.hostname, origin.port):
                continue
            if len(extension) == 2 and extension[1].lower() not in {"html", "htm", "php", "asp", "aspx"}:
                continue
            if address in requested or address in collected:
                continue
            requested.add(address)
            if len(requested) > maximum_source_requests:
                raise SourceUnavailable("Website enthält zu viele verknüpfte Seiten")
            pending.append(address)
            reader.submit(address)
        checkpoint()
        if len(json.dumps(pages, ensure_ascii=True).encode()) > maximum_source_bytes:
            raise SourceUnavailable("Website-Inhalte sind zu umfangreich")
    return finish_capture(archive_directory, pages, pending, unavailable_pages)
