import re

void_elements = {"area", "base", "br", "col", "embed", "frame", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class SourceVisibility:
    def __init__(self, include_hidden):
        self.include_hidden = include_hidden
        self.hidden = []
        self.invisible = []

    def start(self, tag, values):
        if self.hidden:
            if tag not in void_elements:
                self.hidden.append(tag)
            return False
        invisible = (
            bool(self.invisible)
            or "hidden" in values
            or values.get("aria-hidden", "").lower() == "true"
            or re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", values.get("style", ""), re.IGNORECASE)
        )
        if invisible and tag not in void_elements:
            self.invisible.append(tag)
        if tag in {"script", "style", "template"} or invisible and tag in {"input", "textarea", "select", "button"}:
            if tag not in void_elements:
                self.hidden.append(tag)
            return False
        return self.include_hidden or not invisible

    def end(self, tag):
        accepted = self.data()
        for values in [self.hidden, self.invisible]:
            if tag in values:
                del values[len(values) - 1 - values[::-1].index(tag) :]
        return accepted

    def data(self):
        return not self.hidden and (self.include_hidden or not self.invisible)
