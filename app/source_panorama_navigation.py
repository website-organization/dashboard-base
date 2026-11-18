from html import escape
from html.parser import HTMLParser
from itertools import accumulate

from app.agent_files import AgentFileError, AgentFileLimitError, maximum_file_lines, maximum_file_text_bytes, maximum_line_characters
from app.source_document import SourceDocument
from app.source_routes import page_routes
from app.source_text_references import source_text_lines
from app.website_validation import SiteValidationError


class PanoramaNavigationBody(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.offsets = [0, *accumulate(map(len, content.splitlines(keepends=True)))]
        self.position = None
        self.feed(content)
        self.close()

    def handle_starttag(self, tag, attributes):
        if tag == "body" and self.position is None:
            line, column = self.getpos()
            self.position = self.offsets[line - 1] + column + len(self.get_starttag_text())


def wrapped_panorama_address(value):
    chunks, current = [], ""
    for character in value:
        encoded = escape(character, quote=True)
        if len(current) + len(encoded) > 110:
            chunks.append(current)
            current = ""
        current += encoded
    return "\n".join([*chunks, current])


def complete_panorama_navigation(workspace, source):
    files, changed, added = workspace.files(), [], 0
    routes = page_routes(source)
    for page in source["pages"]:
        path = routes[page["url"]]
        if not page.get("panoramas") or path not in files:
            continue
        content = files[path].decode()
        parser = SourceDocument("https://website.invalid/" + path, include_hidden=False, browser_urls=True)
        parser.feed(content)
        parser.close()
        existing = {entry["url"] for entry in parser.document()["links"]}
        navigation = []
        for tour in page["panoramas"]:
            pending = [entry for entry in tour["navigation"] if entry.get("url") and entry["url"] not in existing]
            if not pending:
                continue
            navigation.append('<nav data-panorama-fallback="' + wrapped_panorama_address(tour["initial"]) + '">')
            for entry in pending:
                navigation.extend(['<a href="' + wrapped_panorama_address(entry["url"]) + '">', *source_text_lines(entry["label"]), "</a>"])
                existing.add(entry["url"])
                added += 1
            navigation.append("</nav>")
        if navigation:
            position = PanoramaNavigationBody(content).position
            if position is None:
                raise AgentFileError("Original-Rundgangsnavigation benötigt ein vollständiges eigenes HTML-Dokument", path)
            content = content[:position] + "\n" + "\n".join(navigation) + "\n" + content[position:]
            changed.append({"path": path, "content": content})
    if changed:
        try:
            workspace.apply({"files": changed, "delete": []})
        except AgentFileLimitError as error:
            issue = {
                "path": error.path,
                "code": "original-navigation-file-limits",
                "actual": error.actual,
                "limits": {"lines": maximum_file_lines, "bytes": maximum_file_text_bytes, "longest_line": maximum_line_characters},
                "message": "Originale Rundgangslinks benötigen sichtbaren HTML-Platz; kürze das Layout, nicht die Originalinhalte oder Linkziele.",
            }
            raise SiteValidationError({"step": "content", "issues": [issue]}) from None
    return {"added_original_panorama_links": added, "files": [entry["path"] for entry in changed]}
