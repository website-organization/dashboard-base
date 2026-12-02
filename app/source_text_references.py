import re

from app.agent_files import AgentFileError, AgentFileLimitError, maximum_file_text_bytes, website_text
from app.source_page_scope import original_page_path
from app.source_text_constants import constant_files, constant_marker
from app.source_text_sections import source_text_lines, source_text_sections
from app.source_text_wrappers import expand_source_wrapper, match_source_wrapper

source_text_marker = re.compile(r"\s*\{\{text:([0-9]{1,3}):([0-9]{1,5})\}\}\s*")


def source_text_hints(
    page,
    index,
    paragraph_markup=False,
    compact_wrappers=False,
    maximum_text_lines=90,
    keep_numbered_labels=False,
    text_groups=(),
    constant_texts=False,
):
    return {
        **page,
        "source_page_index": index,
        "text_sections": source_text_sections(
            page, index, paragraph_markup, compact_wrappers, maximum_text_lines, keep_numbered_labels, text_groups, constant_texts
        ),
        **({"text_constants": True} if constant_texts else {}),
        **({"compact_text_wrappers": True} if compact_wrappers else {}),
        "text_refs": [
            {"ref": f"{{{{text:{index}:{position}}}}}", "lines": 1 if constant_texts else len(source_text_lines(value))}
            for position, value in enumerate(page["text"])
        ],
    }


def own_source_page(path, source, routes):
    owner = original_page_path(path)
    for index, page in enumerate(source.get("pages", [])):
        route = routes.get(page.get("url"))
        if not isinstance(route, str):
            continue
        if route in (path, owner):
            return page.get("source_page_index", index), page
    raise AgentFileError("Quelltextreferenzen benötigen ihre zugehörige Seite oder deren benannten Abschnitt", path)


def expand_source_text(response, source=None, routes=None):
    if not isinstance(response, dict) or not isinstance(response.get("files"), list):
        return response
    result, constants = [], {}
    for entry in response["files"]:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("content"), str)
            or not any(token in entry["content"] for token in ("{{text:", "{{paragraphs:", "{{items:"))
        ):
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
            group = constant_marker.fullmatch(line.strip())
            if group and group[1] != "text" and own_page.get("text_constants") is True:
                index, start = int(group[2]), int(group[3])
                end = int(group[4]) if group[4] else -1
                values = own_page.get("text", [])
                if index != own_index or not 0 <= start < end <= len(values) or end - start > 10000:
                    raise AgentFileError("Textgruppe gehört nicht zu ihren Originalabsätzen", path)
                for position in range(start, end):
                    for constant in constant_files(index, position, values[position]):
                        constants[constant["path"]] = constant
                lines.append(line)
                actual["lines"] += 1
                actual["bytes"] += len(line.encode()) + 1
                continue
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
                if own_page.get("text_constants") is True and len(expanded) > 1:
                    for constant in constant_files(index, position, value):
                        previous = constants.get(constant["path"])
                        if previous and previous != constant:
                            raise AgentFileError("Widersprüchliche Textkonstante", path)
                        constants[constant["path"]] = constant
                    expanded = [line]
            elif any(token in line for token in ("{{text:", "{{paragraphs:", "{{items:")):
                raise AgentFileError(
                    f"Ungültige Quelltextreferenz in Zeile {line_number}: {line.strip()[:180]!r}. "
                    "Erlaubte Text-Hüllen: p, h1-h6, li, span, strong, em; kompakt zusätzlich a, td, th. "
                    "In Tabellen td/th auf eigene Zeilen setzen und darin beispielsweise <span>{{text:0:0}}</span> verwenden.",
                    path,
                )
            else:
                expanded = [line]
            actual["lines"] += len(expanded)
            actual["bytes"] += sum(len(value.encode()) + 1 for value in expanded)
            actual["longest_line"] = max(actual["longest_line"], max(map(len, expanded), default=0))
            if actual["bytes"] <= maximum_file_text_bytes:
                lines.extend(expanded)
        if actual["bytes"] > maximum_file_text_bytes:
            raise AgentFileLimitError(path, actual)
        content = "\n".join(lines) + "\n"
        try:
            website_text(content)
        except AgentFileLimitError as error:
            raise AgentFileLimitError(path, error.actual) from None
        result.append({**entry, "content": content})
    for entry in result:
        if entry.get("path", "").startswith("source-texts/") and entry != constants.get(entry["path"]):
            raise AgentFileError("Textkonstanten werden ausschließlich aus der Originalquelle erzeugt", entry["path"])
    return {**response, "files": [entry for entry in result if entry.get("path") not in constants] + list(constants.values())}
