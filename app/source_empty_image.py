import re
from urllib.parse import parse_qsl, urlsplit

from app.source_visibility import void_elements


class EmptyImageContext:
    def __init__(self):
        self.stack = []

    def start(self, tag, values):
        interactive = tag in {"a", "button", "label", "form", "picture", "canvas", "svg", "details", "summary", "video", "audio"}
        interactive |= any(name.startswith(("on", "aria-")) or name in {"role", "tabindex"} for name in values)
        if tag not in void_elements:
            self.stack.append((tag, interactive))

    def end(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def allows(self, values):
        if values.get("alt") != "" or any(interactive for _, interactive in self.stack):
            return False
        if set(values) != {"src", "alt", "data-nxs-id", "data-nxs-s"}:
            return False
        identifier, variant = values["data-nxs-id"], values["data-nxs-s"]
        if not re.fullmatch(r"[1-9][0-9]{0,8}", identifier) or variant not in {"1", "2", "3", "4"}:
            return False
        try:
            parsed = urlsplit(values["src"])
        except ValueError:
            return False
        query = parse_qsl(parsed.query, keep_blank_values=True)
        return (
            parsed.path.rsplit("/", 1)[-1].casefold() == "cmsimage.asp"
            and not parsed.fragment
            and len(query) == 2
            and dict(query) == {"id": identifier, "fkt": variant}
        )
