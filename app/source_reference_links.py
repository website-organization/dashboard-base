from html.parser import HTMLParser
from urllib.parse import urljoin


class SourceReferenceLinks(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.anchor, self.links = url, None, []

    def handle_starttag(self, tag, attributes):
        if tag == "a":
            href = dict(attributes).get("href")
            self.anchor = {"url": urljoin(self.url, href), "text": ""} if href else None

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None

    def handle_data(self, content):
        if self.anchor is not None:
            self.anchor["text"] += " " + " ".join(content.split())
