import html
import re
import textwrap
from pathlib import PurePosixPath

from app.agent_files import AgentFileError, maximum_line_characters


def source_text_lines(value):
    if not isinstance(value, str) or len(value) > 131072:
        raise AgentFileError("Begrenzter unveränderter Quelltextblock erforderlich")
    return textwrap.wrap(html.escape(value), width=130, break_long_words=False, break_on_hyphens=False) or [""]


def source_text_weight(value, paragraph_markup=False, compact_wrappers=False):
    lines = source_text_lines(value)
    if compact_wrappers:
        return 1 if len(lines) == 1 and len(lines[0]) + 60 <= maximum_line_characters else len(lines) + 2
    return len(lines) + (2 if paragraph_markup else 0)


def source_text_sections(
    page,
    index,
    paragraph_markup=False,
    compact_wrappers=False,
    maximum_text_lines=90,
    keep_numbered_labels=False,
    text_groups=(),
    constant_texts=False,
):
    sections, start, total, position = [], 0, 0, 0
    values = page["text"]
    if constant_texts:
        return [
            {"start": 0, "end": len(values), "expanded_lines": len(values), "path": "index.html" if index == 0 else f"pages/page-{index + 1}.html"}
        ]
    weights = [source_text_weight(value, paragraph_markup, compact_wrappers) for value in values]
    while position < len(values):
        end, weight = position + 1, weights[position]
        candidates = [last for first, last in text_groups if first == position and sum(weights[first:last]) <= maximum_text_lines]
        if candidates:
            end = max([end, *candidates])
            weight = sum(weights[position:end])
        while (
            keep_numbered_labels
            and end < len(values)
            and re.match(r"^(?:[0-9]{1,3}|[^\W\d_])[.)]\s+\S", values[end - 1])
            and len(source_text_lines(values[end - 1])) == 1
            and weight + weights[end] <= maximum_text_lines
        ):
            weight += weights[end]
            end += 1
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
