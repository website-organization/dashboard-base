import html
import re
import textwrap
from pathlib import PurePosixPath

from app.agent_files import AgentFileError, AgentFileLimitError, maximum_file_lines, website_text

source_text_marker = re.compile(r"\s*\{\{text:([0-9]{1,3}):([0-9]{1,5})\}\}\s*")


def source_text_lines(value):
    if not isinstance(value, str) or len(value) > 131072:
        raise AgentFileError("Begrenzter unveränderter Quelltextblock erforderlich")
    return textwrap.wrap(html.escape(value), width=130, break_long_words=False, break_on_hyphens=False) or [""]


def source_text_hints(page, index):
    return {
        **page,
        "source_page_index": index,
        "text_refs": [
            {"ref": f"{{{{text:{index}:{position}}}}}", "lines": len(source_text_lines(value))} for position, value in enumerate(page["text"])
        ],
    }


def own_source_page(path, source, routes):
    for index, page in enumerate(source.get("pages", [])):
        route = routes.get(page.get("url"))
        if not isinstance(route, str):
            continue
        base = PurePosixPath(route)
        sections = re.escape(str(base.with_suffix(""))) + r"-(?:part|abschnitt)-[1-9][0-9]*\.html"
        if path == route or re.fullmatch(sections, path):
            return page.get("source_page_index", index), page
    raise AgentFileError("Quelltextreferenzen benötigen ihre zugehörige Seite oder deren benannten Abschnitt", path)


def expand_source_text(response, source=None, routes=None):
    if not isinstance(response, dict) or not isinstance(response.get("files"), list):
        return response
    result = []
    for entry in response["files"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("content"), str) or "{{text:" not in entry["content"]:
            result.append(entry)
            continue
        path = entry.get("path")
        if not isinstance(path, str) or not path.endswith(".html") or not isinstance(source, dict) or not isinstance(routes, dict):
            raise AgentFileError("Quelltextreferenzen sind nur in HTML mit gebundener Originalquelle erlaubt", path)
        own_index, own_page = own_source_page(path, source, routes)
        pages = {page.get("source_page_index", index): page for index, page in enumerate(source.get("pages", []))}
        lines = []
        for line in entry["content"].splitlines():
            marker = source_text_marker.fullmatch(line)
            if marker:
                index, position = int(marker[1]), int(marker[2])
                page = pages.get(index)
                values = page.get("text") if isinstance(page, dict) else None
                if not isinstance(values, list) or position >= len(values):
                    raise AgentFileError("Referenzierter Originalabsatz fehlt", path)
                value = values[position]
                if index != own_index and value not in own_page["text"]:
                    raise AgentFileError("Originalabsatz gehört nicht zur Sprache oder zum Inhalt dieser Seite", path)
                lines.extend(source_text_lines(value))
            elif "{{text:" in line:
                raise AgentFileError("Quelltextreferenz muss eine vollständige eigene Zeile belegen", path)
            else:
                lines.append(line)
            if len(lines) > maximum_file_lines:
                raise AgentFileError("Erweiterte Originaltexte überschreiten die Dateigrenze; benannte Abschnitte verwenden", path)
        content = "\n".join(lines) + "\n"
        try:
            website_text(content)
        except AgentFileLimitError as error:
            raise AgentFileLimitError(path, error.actual) from None
        result.append({**entry, "content": content})
    return {**response, "files": result}
