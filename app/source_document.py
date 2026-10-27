from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


class SourceDocument(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.hidden = []
        self.title = []
        self.in_title = False
        self.text = []
        self.links = []
        self.media = []
        self.forms = []
        self.form = None
        self.anchor = None

    def address(self, value):
        try:
            if value and any(ord(character) < 32 or ord(character) == 127 for character in value):
                return None
            address = urljoin(self.url, value or "")
            parsed = urlsplit(address)
            if parsed.port == 0:
                return None
        except ValueError:
            return None
        if parsed.scheme not in {"http", "https", "mailto", "tel"} or parsed.username is not None or parsed.password is not None:
            return None
        if len(address) > 4096 or any(ord(character) < 32 for character in address):
            return None
        return address

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag in {"script", "style", "template"}:
            self.hidden.append(tag)
        if self.hidden:
            return
        if tag == "title":
            self.in_title = True
        if tag == "a":
            address = self.address(values.get("href")) if "href" in values else None
            self.anchor = {"url": address, "text": values.get("aria-label", "")} if address else None
        if tag in {"img", "video", "audio", "source"} and values.get("src"):
            address = self.address(values["src"])
            if address and urlsplit(address).scheme in {"http", "https"}:
                self.media.append({"url": address, "kind": tag, "alt": values.get("alt", "")})
        if tag == "form":
            action = self.address(values.get("action"))
            self.form = {"action": action, "method": values.get("method", "get").lower(), "fields": [], "requires_session": False}
            self.forms.append(self.form)
        if self.form is not None and tag in {"input", "textarea", "select", "button"}:
            kind = values.get("type", "text" if tag == "input" else tag).lower()
            if kind in {"hidden", "password"}:
                self.form["requires_session"] = True
                return
            field = {"name": values.get("name", ""), "type": kind, "required": "required" in values}
            if kind in {"radio", "checkbox", "submit"} and "value" in values:
                field["value"] = values["value"]
            self.form["fields"].append(field)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None
        if tag == "form":
            self.form = None

    def handle_data(self, content):
        if self.hidden:
            return
        value = " ".join(content.split())
        if not value:
            return
        if self.in_title:
            self.title.append(value)
        else:
            self.text.append(value)
        if self.anchor is not None:
            self.anchor["text"] += (" " if self.anchor["text"] else "") + value

    def document(self):
        links = self.links + ([self.anchor] if self.anchor is not None else [])
        return {"url": self.url, "title": " ".join(self.title), "text": self.text, "links": links, "media": self.media, "forms": self.forms}
