import hashlib
import json
import re
import time
from email.message import Message
from urllib.parse import urldefrag, urlsplit

from app.source_capture_checkpoint import checkpoint_pages, finish_capture
from app.source_capture_enrichment import enrich_captured_page
from app.source_cookies import RedirectCookies
from app.source_document import SourceDocument
from app.source_embeds import embedded_document_addresses
from app.source_http import SourceHttpError, SourceNotHtml, SourceUnavailable, fetch_public
from app.source_limits import maximum_source_bytes, maximum_source_pages, maximum_source_requests
from app.source_reader import SourceReader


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
    origin = urlsplit(pages[0]["url"]) if pages else None
    scripts = {entry["url"]: entry for page in pages for entry in page.get("scripts", []) if entry.get("url") and entry.get("text")}
    caches = ({}, scripts, {}, {}, {})
    unavailable_pages = list((previous or {}).get("unavailable_pages", []))
    deferred, attempted, findings = [], set(), []
    for address in pending:
        reader.submit(address)

    def checkpoint(extra=(), findings=()):
        checkpoint_pages(archive_directory, pages, [*pending, *deferred], unavailable_pages, extra, findings)

    while pending:
        if time.monotonic() > deadline:
            checkpoint(findings=["Website-Umfang oder Einlesezeit überschritten"])
            break
        requested_url = pending.pop(0)
        if requested_url in attempted:
            continue
        attempted.add(requested_url)
        checkpoint([requested_url])
        existing = next((page for page in pages if requested_url in [page["url"], *page.get("aliases", [])]), None)
        try:
            page = existing or reader.read(requested_url)
        except SourceNotHtml:
            if not pages:
                raise
            for original in pages:
                for link in original.get("links", []):
                    if urldefrag(link["url"])[0] == requested_url:
                        link["download"] = True
                for element in original.get("interactive_elements", []):
                    attributes = element.get("attributes", {})
                    if element.get("tag") == "a" and urldefrag(attributes.get("href", ""))[0] == requested_url:
                        attributes["data-original-download"] = "true"
            checkpoint()
            continue
        except SourceUnavailable as error:
            if isinstance(error, SourceHttpError) and error.status in {404, 410}:
                unavailable_pages[:] = [entry for entry in unavailable_pages if entry["url"] != requested_url]
                unavailable_pages.append({"url": requested_url, "status": error.status})
            else:
                deferred.append(requested_url)
                findings.append(requested_url + ": " + str(error))
            checkpoint(findings=findings)
            continue
        target = urlsplit(page["url"])
        if origin is None:
            origin = target
        if (target.scheme, target.hostname, target.port) != (origin.scheme, origin.hostname, origin.port):
            deferred.append(requested_url)
            findings.append(requested_url + ": Verknüpfte Seite verlässt die freigegebene Website")
            checkpoint(findings=findings)
            continue
        canonical = urldefrag(page["url"])[0]
        if existing is None:
            existing = next((entry for entry in pages if entry["url"] == canonical), None)
            if existing:
                existing["aliases"] = sorted(set([*existing["aliases"], urldefrag(requested_url)[0]]))
                page = existing
        if existing is None and len(pages) >= maximum_source_pages:
            pending.insert(0, requested_url)
            checkpoint(findings=["Website-Seitenlimit erreicht"])
            break
        if existing is None:
            if canonical in collected:
                canonical = urldefrag(requested_url)[0]
                if canonical in collected:
                    deferred.append(requested_url)
                    checkpoint(findings=["Website-Adresse liefert widersprüchliche Seitenvarianten"])
                    continue
                page["url"] = canonical
            page["aliases"] = [urldefrag(requested_url)[0]]
            pages.append(page)
        collected.add(canonical)
        checkpoint([requested_url])
        failures = enrich_captured_page(page, reader, deadline, caches, lambda requested_url=requested_url: checkpoint([requested_url]))
        if failures:
            deferred.append(requested_url)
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
    return finish_capture(archive_directory, pages, list(dict.fromkeys([*pending, *deferred])), unavailable_pages, findings)
