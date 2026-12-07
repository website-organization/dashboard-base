import time
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from urllib.parse import urlsplit

from app.source_capture_enrichment import enrich_captured_page
from app.source_http import SourceUnavailable


class SourceReader:
    def __init__(self, document, deadline, parallel, previous=None, enrich=False):
        self.document, self.deadline, self.enrich = document, deadline, enrich
        self.executor = ThreadPoolExecutor(max_workers=64) if parallel else None
        self.pending = {}
        pages = (previous or {}).get("pages", [])
        self.origin = urlsplit(pages[0]["url"]) if pages else None
        self.known = {address: page for page in pages for address in [page["url"], *page.get("aliases", [])]}
        scripts = {entry["url"]: entry for page in pages for entry in page.get("scripts", []) if entry.get("url") and entry.get("text")}
        self.caches = ({}, scripts, {}, {}, {})

    def __enter__(self):
        return self

    def __exit__(self, *arguments):
        if self.executor:
            self.executor.shutdown(wait=True, cancel_futures=True)

    def fetch(self, url):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise SourceUnavailable("Website-Einlesezeit überschritten")
        page = deepcopy(self.known[url]) if url in self.known else self.document(url, timeout=min(20, remaining))
        target = urlsplit(page["url"])
        if self.origin is None:
            self.origin = target
        same_origin = (target.scheme, target.hostname, target.port) == (self.origin.scheme, self.origin.hostname, self.origin.port)
        if self.enrich and same_origin:
            enrich_captured_page(page, self, self.deadline, self.caches, lambda: None)
        return page

    def submit(self, url):
        if self.executor and url not in self.pending:
            self.pending[url] = self.executor.submit(self.fetch, url)

    def read(self, url):
        return self.pending.pop(url).result() if self.executor else self.fetch(url)
