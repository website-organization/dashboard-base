from html.parser import HTMLParser
from urllib.parse import parse_qsl, urljoin, urlsplit, urlunsplit


class OriginalNavigationForms(HTMLParser):
    def __init__(self, path, allowed):
        super().__init__(convert_charrefs=True)
        self.base, self.allowed = "https://website.invalid/" + path, allowed
        self.forms, self.active, self.invalid = [], None, False
        self.disabled_fieldsets = []

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if "form" in values or tag == "base":
            self.invalid = True
        if tag == "fieldset":
            self.disabled_fieldsets.append("disabled" in values)
        if tag == "form":
            if self.active is not None:
                self.invalid = True
            self.active = {
                "index": len(self.forms),
                "action": urljoin(self.base, values.get("action") or ""),
                "pairs": [],
                "submits": 0,
                "valid": (values.get("method") or "get").lower() == "get" and not any(self.disabled_fieldsets),
            }
            self.active["valid"] &= set(values) <= {"action", "method", "target", "rel", "class", "id"}
            self.forms.append(self.active)
        active = self.active
        if active is None:
            return
        if len(values) != len(attributes) or any(name.startswith("on") for name in values) or "disabled" in values:
            active["valid"] = False
        if tag == "input":
            if (values.get("type") or "text").lower() != "hidden" or not values.get("name") or values.get("name") == "_charset_":
                active["valid"] = False
            if not set(values) <= {"type", "name", "value", "id", "class"}:
                active["valid"] = False
            active["pairs"].append((values.get("name"), values.get("value", "")))
        elif tag == "button":
            if (values.get("type") or "submit").lower() != "submit" or not set(values) <= {"type", "class", "id"}:
                active["valid"] = False
            active["submits"] += 1
        elif tag in {"select", "textarea", "script", "template"}:
            active["valid"] = False

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)

    def handle_endtag(self, tag):
        if tag == "fieldset" and self.disabled_fieldsets:
            self.disabled_fieldsets.pop()
        if tag == "form":
            self.active = None

    def result(self):
        if self.invalid or self.active is not None:
            return {}
        result = {}
        for form in self.forms:
            if not form["valid"] or form["submits"] != 1 or not form["pairs"]:
                continue
            for address in self.allowed:
                try:
                    parsed = urlsplit(address)
                    pairs = parse_qsl(parsed.query, keep_blank_values=True, errors="strict")
                except (ValueError, UnicodeError):
                    continue
                if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password or parsed.fragment or not parsed.query:
                    continue
                action = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
                if form["action"] == action and form["pairs"] == pairs:
                    result[form["index"]] = address
                    break
        return result


def original_navigation_forms(content, path, allowed):
    parser = OriginalNavigationForms(path, allowed)
    parser.feed(content)
    parser.close()
    return parser.result()
