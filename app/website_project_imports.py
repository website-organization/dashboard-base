import re
from html.parser import HTMLParser

module_pattern = r"(?:\bfrom\s*|\bimport\s*(?:\(\s*)?)[\"']([^\"']+)[\"']"


class ProjectImports(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.references = []
        self.inline = False

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "script":
            if values.get("src"):
                self.references.append(values["src"])
            self.inline = (values.get("type") or "").lower() in {"", "module", "text/javascript", "application/javascript"}
        if tag == "link" and {"stylesheet", "modulepreload"}.intersection((values.get("rel") or "").lower().split()) and values.get("href"):
            self.references.append(values["href"])

    def handle_endtag(self, tag):
        if tag == "script":
            self.inline = False

    def handle_data(self, data):
        if self.inline:
            self.references.extend(re.findall(module_pattern, data))


def project_import_references(path, content):
    text = content.decode("utf-8")
    if path.suffix == ".html":
        parser = ProjectImports()
        parser.feed(text)
        parser.close()
        return parser.references
    if path.suffix == ".css":
        return re.findall(r"@import\s*(?:url\(\s*)?[\"']?([^\"'\s);]+)", text)
    return re.findall(module_pattern, text)
