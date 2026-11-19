import re
from html.parser import HTMLParser

text_tags = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "label", "button", "a"}
void_tags = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
block_tags = {"div", "section", "article", "aside", "main", "nav", "p", "ul", "ol", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6"}


class StaticTextTargets(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = [{"tag": "", "path": "", "counts": {}, "ignored": False, "blocked": False}]
        self.targets = []

    def handle_starttag(self, tag, attributes):
        parent, values = self.stack[-1], dict(attributes)
        parent["counts"][tag] = parent["counts"].get(tag, 0) + 1
        if tag in block_tags:
            for ancestor in self.stack:
                ancestor["blocked"] = True
        if tag == "br":
            self.handle_data(" ")
        identifier = values.get("id", "")
        path = ""
        if identifier and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", identifier):
            path = "#" + identifier
        elif parent["path"] and parent["tag"] != "table":
            path = parent["path"] + " > " + tag + ":nth-of-type(" + str(parent["counts"][tag]) + ")"
        if len(path) > 400:
            path = ""
        ignored = parent["ignored"] or tag in {"script", "style", "template"} or "hidden" in values or values.get("aria-hidden") == "true"
        if tag not in void_tags:
            self.stack.append({"tag": tag, "path": path, "counts": {}, "ignored": ignored, "blocked": False, "text": ""})

    def handle_endtag(self, tag):
        match = next((index for index in range(len(self.stack) - 1, 0, -1) if self.stack[index]["tag"] == tag), None)
        if match is None:
            return
        nodes, self.stack = self.stack[match:], self.stack[:match]
        for node in reversed(nodes):
            text = " ".join(node["text"].split())
            if node["tag"] in text_tags and node["path"] and not node["ignored"] and not node["blocked"] and 0 < len(text) <= 200:
                self.targets.append({"selector": node["path"], "text": text})

    def handle_data(self, value):
        if self.stack[-1]["ignored"]:
            return
        for node in self.stack[1:]:
            if node["tag"] in text_tags:
                node["text"] += value


def static_text_targets(files):
    pages = []
    for entry in files:
        if not entry["path"].endswith(".html") or not isinstance(entry.get("content"), str):
            continue
        parser = StaticTextTargets()
        parser.feed(entry["content"])
        parser.close()
        pages.append({"path": entry["path"], "targets": parser.targets[:128]})
    return {"policy": 1, "scope": "Unexecuted static HTML only; no visibility, runtime or function proof", "pages": pages}
