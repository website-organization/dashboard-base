from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from app.source_visibility import void_elements


class SourceBehavior(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.base, self.has_base = url, False
        self.elements, self.scripts, self.stack = [], [], []
        self.script, self.ignored = None, []

    def address(self, value):
        try:
            address = urljoin(self.base, value)
            parsed = urlsplit(address)
            if parsed.scheme in {"http", "https"} and parsed.hostname and parsed.username is None and parsed.password is None:
                return address
        except ValueError:
            pass
        return None

    def handle_starttag(self, tag, attributes):
        values = {name: value or "" for name, value in attributes}
        if self.ignored:
            if tag not in void_elements:
                self.ignored.append(tag)
            return
        if tag in {"style", "template"}:
            self.ignored.append(tag)
            return
        if tag == "base" and not self.has_base:
            address = self.address(values.get("href", ""))
            if address:
                self.base, self.has_base = address, True
        if tag == "script":
            kind = values.get("type", "").lower()
            if kind in {"", "module", "text/javascript", "application/javascript"}:
                if len(self.scripts) >= 32:
                    raise ValueError("Website enthält zu viele Skripte")
                self.script = {"url": self.address(values["src"]) if values.get("src") else None, "text": ""}
                self.scripts.append(self.script)
            else:
                self.ignored.append(tag)
            return
        if tag == "link" and "modulepreload" in values.get("rel", "").lower().split():
            address = self.address(values.get("href", ""))
            if address:
                if len(self.scripts) >= 32:
                    raise ValueError("Website enthält zu viele Skripte")
                self.scripts.append({"url": address, "text": ""})
        if values.get("type", "").lower() in {"password", "hidden"}:
            return
        fields = {"id", "class", "name", "type", "for", "action", "method", "value", "checked", "selected", "required", "disabled", "hidden"}
        fields |= {"min", "max", "step", "multiple", "role", "aria-controls", "aria-expanded", "open"}
        fields |= {"src", "controls", "loop", "muted", "autoplay", "poster", "download", "form"}
        fields |= {"href", "rel", "target"}
        selected = {name: value for name, value in values.items() if name in fields or name.startswith(("data-", "aria-", "on"))}
        if tag == "a" and "href" in selected:
            selected["href"] = self.address(selected["href"]) or selected["href"]
        if tag in {"frame", "iframe", "object", "embed"}:
            for name in {"src", "data"} & set(values):
                selected[name] = self.address(values[name]) or values[name]
        relevant = tag in {"form", "input", "select", "option", "textarea", "button", "label", "output", "details", "summary"}
        relevant = relevant or tag in {"frame", "iframe", "object", "embed", "audio", "video", "canvas"}
        parent = next((index for _, index in reversed(self.stack) if index is not None), None)
        index = None
        if selected or relevant:
            if len(self.elements) >= 512 or sum(len(value) for value in selected.values()) > 8192:
                raise ValueError("Interaktive Website-Struktur ist zu umfangreich")
            index = len(self.elements)
            self.elements.append({"tag": tag, "attributes": selected, "parent": parent, "text": ""})
        if tag not in void_elements:
            self.stack.append((tag, index))

    def handle_endtag(self, tag):
        if self.ignored:
            if tag in self.ignored:
                del self.ignored[len(self.ignored) - 1 - self.ignored[::-1].index(tag) :]
            return
        if tag == "script":
            self.script = None
            return
        for position in range(len(self.stack) - 1, -1, -1):
            if self.stack[position][0] == tag:
                del self.stack[position:]
                break

    def handle_data(self, content):
        if self.ignored:
            return
        if self.script is not None:
            if len(self.script["text"].encode()) + len(content.encode()) > 256 * 1024:
                raise ValueError("Inline-Website-Skript ist zu umfangreich")
            self.script["text"] += content
        else:
            parent = next((index for _, index in reversed(self.stack) if index is not None), None)
            if parent is not None:
                entry = self.elements[parent]
                entry["text"] = (entry["text"] + " " + " ".join(content.split())).strip()[:2048]
