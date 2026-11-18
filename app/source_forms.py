from html import unescape


class SourceForms:
    def __init__(self, url):
        self.url = url
        self.forms = []
        self.form = None
        self.field = None
        self.option = None
        self.owners = {}

    def owner(self, values):
        if "form" in values:
            return self.owners.setdefault(values["form"], {"fields": [], "requires_session": False})
        return self.form

    def hide(self, values):
        owner = self.owner(values)
        if owner is not None:
            owner["requires_session"] = True

    def start(self, tag, values, address):
        if tag == "form":
            action = address(values["action"]) if values.get("action") else self.url
            method = (values.get("method") or "get").lower()
            if method not in {"get", "post", "dialog"}:
                method = "get"
            enctype = (values.get("enctype") or "application/x-www-form-urlencoded").lower()
            if enctype not in {"application/x-www-form-urlencoded", "multipart/form-data", "text/plain"}:
                enctype = "application/x-www-form-urlencoded"
            self.form = self.owners.setdefault(values["id"], {"fields": [], "requires_session": False}) if values.get("id") else None
            if self.form is None:
                self.form = {"fields": [], "requires_session": False}
            self.form.update(
                {
                    "action": action,
                    "method": method,
                    "enctype": enctype,
                }
            )
            self.forms.append(self.form)
        if tag == "option" and self.field is not None and self.field["type"] == "select":
            self.end("option")
            self.option = {"value": values.get("value"), "selected": "selected" in values, "disabled": "disabled" in values, "label": ""}
            self.field["options"].append(self.option)
        owner = self.owner(values)
        if owner is None:
            return
        if tag in {"input", "textarea", "select", "button"}:
            kind = values.get("type", "submit" if tag == "button" else "text") if tag in {"input", "button"} else tag
            kind = kind.lower() or ("submit" if tag == "button" else "text")
            valid = {"button", "checkbox", "color", "date", "datetime-local", "email", "file", "hidden", "image", "month", "number"}
            valid |= {"password", "radio", "range", "reset", "search", "submit", "tel", "text", "time", "url", "week"}
            if tag == "input" and kind not in valid:
                kind = "text"
            if tag == "button" and kind not in {"submit", "button", "reset"}:
                kind = "submit"
            if kind in {"hidden", "password"}:
                owner["requires_session"] = True
                return
            field = {"name": values.get("name", ""), "type": kind, "required": "required" in values, "disabled": "disabled" in values}
            if tag in {"input", "button"}:
                field["value"] = values.get("value", "on" if kind in {"radio", "checkbox"} else "")
            if kind in {"radio", "checkbox"}:
                field["checked"] = "checked" in values
            for name in ["min", "max", "step", "pattern", "minlength", "maxlength", "accept", "size"]:
                if name in values:
                    field[name] = values[name]
            if tag == "select":
                field.update(options=[], multiple="multiple" in values)
            if tag == "textarea":
                field["value"] = ""
            owner["fields"].append(field)
            if tag in {"select", "textarea"}:
                self.field = field

    def data(self, content):
        if self.field is not None and self.field["type"] == "textarea":
            self.field["value"] += content
        if self.option is not None:
            self.option["label"] += content

    def end(self, tag):
        if tag in {"textarea", "form"} and self.field is not None and self.field["type"] == "textarea":
            value = self.field["value"].replace("\r\n", "\n").replace("\r", "\n")
            self.field["value"] = unescape(value).removeprefix("\n").replace("\r\n", "\n").replace("\r", "\n")
        if tag in {"option", "select", "form"} and self.option is not None:
            self.option["label"] = " ".join(self.option["label"].split())
            if self.option["value"] is None:
                self.option["value"] = self.option["label"]
            self.option = None
        if tag in {"select", "textarea", "form"}:
            self.field = None
        if tag == "form":
            self.form = None
