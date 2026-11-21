import re

from app.agent_files import AgentFileError, maximum_line_characters

source_text_attribute = r'(?:class|id)="[A-Za-z_][A-Za-z0-9_ -]*"|aria-current="(?:page|step|location|date|time|true|false)"|tabindex="(?:-1|0)"'
source_link_attribute = (
    r'href="[^"<>\x00-\x1f\x7f]{1,4096}"|target="_(?:blank|self)"|'
    r'rel="(?:noopener|noreferrer|nofollow|external)(?: (?:noopener|noreferrer|nofollow|external)){0,3}"|'
    r'download(?:="[^"<>\x00-\x1f\x7f]{0,150}")?'
)
source_text_wrapper = re.compile(
    r"\s*(?P<opening><(?P<tag>p|h[1-6]|li|span|strong|em)(?:\s+(?:" + source_text_attribute + r")){0,3}>)"
    r"\s*(?P<marker>\{\{text:[0-9]{1,3}:[0-9]{1,5}\}\})\s*</(?P=tag)>\s*"
)
source_text_nested_wrapper = re.compile(
    r"\s*(?P<opening><(?P<tag>p|h[1-6]|li|span|strong|em)(?:\s+(?:" + source_text_attribute + r")){0,3}>"
    r"\s*<(?P<inner>span|strong|em)(?:\s+(?:" + source_text_attribute + r")){0,3}>)"
    r"\s*(?P<marker>\{\{text:[0-9]{1,3}:[0-9]{1,5}\}\})\s*(?P<closing></(?P=inner)>\s*</(?P=tag)>)\s*"
)
source_text_link_wrapper = re.compile(
    r"\s*(?P<opening><(?P<tag>a)(?:\s+(?:" + source_link_attribute + "|" + source_text_attribute + r")){1,6}>)"
    r"\s*(?P<marker>\{\{text:[0-9]{1,3}:[0-9]{1,5}\}\})\s*</a>\s*"
)

source_table_wrapper = re.compile(
    r'\s*(?P<opening><(?P<tag>td|th)(?:\s+scope="(?:col|row|colgroup|rowgroup)")?>)'
    r"\s*(?P<marker>\{\{text:[0-9]{1,3}:[0-9]{1,5}\}\})\s*</(?P=tag)>\s*"
)


def match_source_wrapper(line, compact):
    match = source_text_wrapper.fullmatch(line) or source_text_nested_wrapper.fullmatch(line)
    if match or not compact:
        return match
    cell = source_table_wrapper.fullmatch(line)
    if cell and (cell["tag"] == "th" or cell["opening"] == "<td>"):
        return cell
    return source_text_link_wrapper.fullmatch(line)


def expand_source_wrapper(wrapper, lines, compact, path):
    opening, closing = wrapper["opening"], wrapper.groupdict().get("closing") or "</" + wrapper["tag"] + ">"
    if compact:
        if len(opening + closing) > 60 and wrapper["tag"] != "a":
            raise AgentFileError("Kompakte Originaltext-Hülle überschreitet 60 Zeichen", path)
        combined = opening + lines[0] + closing
        return [combined] if len(lines) == 1 and len(combined) <= maximum_line_characters else [opening, *lines, closing]
    if opening != "<" + wrapper["tag"] + ">":
        return [opening, *lines, closing]
    lines[0] = opening + lines[0]
    lines[-1] += closing
    return lines
