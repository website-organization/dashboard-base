import html
import re
import textwrap
from pathlib import PurePosixPath

from app.agent_files import AgentFileError, AgentFileLimitError, maximum_file_lines, maximum_file_text_bytes, maximum_line_characters, website_text
from app.source_text_wrappers import expand_source_wrapper, match_source_wrapper

source_text_marker = re.compile(r"\s*\{\{text:([0-9]{1,3}):([0-9]{1,5})\}\}\s*")


def source_text_lines(value):
    if not isinstance(value, str) or len(value) > 131072:
        raise AgentFileError("Begrenzter unveränderter Quelltextblock erforderlich")
    return textwrap.wrap(html.escape(value), width=130, break_long_words=False, break_on_hyphens=False) or [""]


def source_text_weight(value, paragraph_markup=False, compact_wrappers=False):
    lines = source_text_lines(value)
    if compact_wrappers:
        return 1 if len(lines) == 1 and len(lines[0]) + 60 <= maximum_line_characters else len(lines) + 2
    return len(lines) + (2 if paragraph_markup else 0)


def source_text_hints(page, index, paragraph_markup=False, compact_wrappers=False, maximum_text_lines=90, keep_numbered_labels=False):
    return {
        **page,
        "source_page_index": index,
        "text_sections": source_text_sections(page, index, paragraph_markup, compact_wrappers, maximum_text_lines, keep_numbered_labels),
        **({"compact_text_wrappers": True} if compact_wrappers else {}),
        "text_refs": [
            {"ref": f"{{{{text:{index}:{position}}}}}", "lines": len(source_text_lines(value))} for position, value in enumerate(page["text"])
        ],
    }


def source_text_sections(page, index, paragraph_markup=False, compact_wrappers=False, maximum_text_lines=90, keep_numbered_labels=False):
    sections, start, total, position = [], 0, 0, 0
    values = page["text"]
    weights = [source_text_weight(value, paragraph_markup, compact_wrappers) for value in values]
    while position < len(values):
        end, weight = position + 1, weights[position]
        while (
            keep_numbered_labels
            and end < len(values)
            and re.match(r"^(?:[0-9]{1,3}|[^\W\d_])[.)]\s+\S", values[end - 1])
            and len(source_text_lines(values[end - 1])) == 1
            and weight + weights[end] <= maximum_text_lines
        ):
            weight += weights[end]
            end += 1
        if keep_numbered_labels and values[end - 1].endswith((":", "：")):
            last = end
            boundary = re.compile(r"[.!?。！？]$|^(?:[0-9]+|[^\W\d_])[.)]\s")
            while last < len(values) and not boundary.search(values[last]):
                last += 1
            if last > end and sum(weights[position:last]) <= maximum_text_lines:
                end, weight = last, sum(weights[position:last])
        if total and total + weight > maximum_text_lines:
            sections.append({"start": start, "end": position, "expanded_lines": total})
            start, total = position, 0
        total += weight
        position = end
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
        for line_number, line in enumerate(entry["content"].splitlines(), 1):
            compact = own_page.get("compact_text_wrappers") is True
            wrapper = match_source_wrapper(line, compact)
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
                    expanded = expand_source_wrapper(wrapper, expanded, compact, path)
                elif compact:
                    raise AgentFileError("Kompakte Originaltexte benötigen eine vollständige semantische Elementhülle", path)
            elif "{{text:" in line:
                raise AgentFileError(
                    f"Ungültige Quelltextreferenz in Zeile {line_number}: {line.strip()[:180]!r}. "
                    "Erlaubte Text-Hüllen: p, h1-h6, li, span, strong, em; kompakt zusätzlich a. "
                    "In Tabellen td/th auf eigene Zeilen setzen und darin beispielsweise <span>{{text:0:0}}</span> verwenden.",
                    path,
                )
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
