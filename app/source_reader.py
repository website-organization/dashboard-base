import time
from concurrent.futures import ThreadPoolExecutor

from app.source_http import SourceUnavailable


class SourceReader:
    def __init__(self, document, deadline, parallel):
        self.document, self.deadline = document, deadline
        self.executor = ThreadPoolExecutor(max_workers=4) if parallel else None
        self.pending = {}

    def __enter__(self):
        return self

    def __exit__(self, *arguments):
        if self.executor:
            self.executor.shutdown(wait=True, cancel_futures=True)

    def fetch(self, url):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise SourceUnavailable("Website-Einlesezeit überschritten")
        return self.document(url, timeout=min(20, remaining))

    def submit(self, url):
        if self.executor:
            self.pending[url] = self.executor.submit(self.fetch, url)

    def read(self, url):
        return self.pending.pop(url).result() if self.executor else self.fetch(url)
