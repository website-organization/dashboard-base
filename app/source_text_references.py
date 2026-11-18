import html
import re
import textwrap
from pathlib import PurePosixPath

from app.agent_files import AgentFileError, AgentFileLimitError, maximum_file_lines, maximum_file_text_bytes, maximum_line_characters, website_text

source_text_marker = re.compile(r"\s*\{\{text:([0-9]{1,3}):([0-9]{1,5})\}\}\s*")
source_text_wrapper = re.compile(
    r'\s*(?P<opening><(?P<tag>p|h[1-6]|li|span|strong|em)(?:\s+(?:class|id)="[A-Za-z_][A-Za-z0-9_ -]*"){0,2}>)'
    r"\s*(?P<marker>\{\{text:[0-9]{1,3}:[0-9]{1,5}\}\})\s*</(?P=tag)>\s*"
)


def source_text_lines(value):
    if not isinstance(value, str) or len(value) > 131072:
        raise AgentFileError("Begrenzter unveränderter Quelltextblock erforderlich")
    return textwrap.wrap(html.escape(value), width=130, break_long_words=False, break_on_hyphens=False) or [""]


def source_text_hints(page, index, paragraph_markup=False):
    return {
        **page,
        "source_page_index": index,
        "text_sections": source_text_sections(page, index, paragraph_markup),
        "text_refs": [
            {"ref": f"{{{{text:{index}:{position}}}}}", "lines": len(source_text_lines(value))} for position, value in enumerate(page["text"])
        ],
    }


def source_text_sections(page, index, paragraph_markup=False):
    sections, start, total = [], 0, 0
    for position, value in enumerate(page["text"]):
        weight = len(source_text_lines(value)) + (2 if paragraph_markup else 0)
        if total and total + weight > 90:
            sections.append({"start": start, "end": position, "expanded_lines": total})
            start, total = position, 0
        total += weight
    sections.append({"start": start, "end": len(page["text"]), "expanded_lines": total})
    path = PurePosixPath("index.html" if index == 0 else f"pages/page-{index + 1}.html")
    return [
        {**section, "path": str(path) if part == 0 else str(path.with_suffix("")) + f"-abschnitt-{part + 1}.html"}
        for part, section in enumerate(sections)
    ]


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
        lines, actual = [], {"lines": 0, "bytes": 0, "longest_line": 0}
        for line in entry["content"].splitlines():
            wrapper = source_text_wrapper.fullmatch(line)
            marker = source_text_marker.fullmatch(wrapper["marker"] if wrapper else line)
            if marker:
                index, position = int(marker[1]), int(marker[2])
                page = pages.get(index)
                values = page.get("text") if isinstance(page, dict) else None
                if not isinstance(values, list) or position >= len(values):
                    raise AgentFileError("Referenzierter Originalabsatz fehlt", path)
                value = values[position]
                if index != own_index and value not in own_page["text"]:
                    raise AgentFileError("Originalabsatz gehört nicht zur Sprache oder zum Inhalt dieser Seite", path)
                expanded = source_text_lines(value)
                if wrapper:
                    if wrapper["opening"] != "<" + wrapper["tag"] + ">":
                        expanded = [wrapper["opening"], *expanded, "</" + wrapper["tag"] + ">"]
                    else:
                        expanded[0] = wrapper["opening"] + expanded[0]
                        expanded[-1] += "</" + wrapper["tag"] + ">"
            elif "{{text:" in line:
                raise AgentFileError("Quelltextreferenz muss eine vollständige eigene Zeile belegen", path)
            else:
                expanded = [line]
            actual["lines"] += len(expanded)
            actual["bytes"] += sum(len(value.encode()) + 1 for value in expanded)
            actual["longest_line"] = max(actual["longest_line"], max(map(len, expanded), default=0))
            if actual["lines"] <= maximum_file_lines and actual["bytes"] <= maximum_file_text_bytes:
                lines.extend(expanded)
        if actual["lines"] > maximum_file_lines or actual["bytes"] > maximum_file_text_bytes or actual["longest_line"] > maximum_line_characters:
            raise AgentFileLimitError(path, actual)
        content = "\n".join(lines) + "\n"
        try:
            website_text(content)
        except AgentFileLimitError as error:
            raise AgentFileLimitError(path, error.actual) from None
        result.append({**entry, "content": content})
    return {**response, "files": result}
