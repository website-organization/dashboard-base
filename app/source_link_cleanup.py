from html.parser import HTMLParser
from itertools import accumulate
from urllib.parse import urljoin, urlsplit

from app.source_panorama_navigation import complete_panorama_navigation
from app.source_routes import page_routes, routed_address
from app.website_form_transfer import transferred_source


class OriginalLinkCleanup(HTMLParser):
    def __init__(self, content, path, allowed):
        super().__init__(convert_charrefs=False)
        self.content, self.base, self.allowed = content, "https://website.invalid/" + path, allowed
        self.offsets = [0, *accumulate(map(len, content.splitlines(keepends=True)))]
        self.anchors, self.removed = [], []
        self.removed_links = 0

    def remove_tag(self, length=None):
        line, column = self.getpos()
        start = self.offsets[line - 1] + column
        self.removed.append((start, start + length if length is not None else self.content.index(">", start) + 1))

    def handle_starttag(self, tag, attributes):
        if tag != "a":
            return
        href = dict(attributes).get("href")
        href = href.translate({9: None, 10: None, 13: None}) if href is not None else None
        try:
            address = urljoin(self.base, href) if href is not None else None
            remove = address is not None and urlsplit(address).hostname != "website.invalid" and address not in self.allowed
        except ValueError:
            remove = True
        self.anchors.append(remove)
        if remove:
            self.remove_tag(len(self.get_starttag_text()))
            self.removed_links += 1

    def handle_endtag(self, tag):
        if tag == "a" and self.anchors and self.anchors.pop():
            self.remove_tag()

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        if tag == "a":
            self.anchors.pop()

    def result(self):
        content = self.content
        for start, end in reversed(self.removed):
            content = content[:start] + content[end:]
        return content


def normalize_source_links(workspace, source):
    navigation = complete_panorama_navigation(workspace, source)
    routes = page_routes(source)
    allowed = {routed_address(link["url"], routes) for page in source["pages"] for link in page["links"]}
    files, removed = [], 0
    for path, content in workspace.files().items():
        if not path.endswith(".html"):
            continue
        parser = OriginalLinkCleanup(content.decode(), path, allowed)
        parser.feed(parser.content)
        parser.close()
        if parser.removed_links:
            files.append({"path": path, "content": parser.result()})
            removed += parser.removed_links
    if files:
        workspace.apply({"files": files, "delete": []})
    paths = sorted(set(navigation["files"]) | {entry["path"] for entry in files})
    return {**navigation, "removed_unapproved_links": removed, "files": paths}


def prepare_source_links(progress, workspace, snapshot):
    cleanup = normalize_source_links(workspace, transferred_source(progress))
    if cleanup["removed_unapproved_links"] or cleanup["added_original_panorama_links"]:
        progress.save(
            "SOURCE_LINKS_READY",
            response=snapshot(workspace, progress.state["base_names"]),
            source_link_cleanup=cleanup,
            feedback=None,
            validation_error=None,
        )
