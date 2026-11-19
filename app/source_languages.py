import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


def source_language(value):
    value = value.strip()
    if value.casefold() == "gb":
        value = "en"
    if len(value) <= 64 and re.fullmatch(r"(?:[A-Za-z]{2,8}|[ix])(?:-[A-Za-z0-9]{1,8})*", value):
        return value
    return None


class SourceLanguages(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.html, self.cms, self.active = url, "", [], []

    def handle_starttag(self, tag, attributes):
        values = {name: value or "" for name, value in attributes}
        if tag == "html":
            self.html = values.get("lang", values.get("xml:lang", "")).strip()
        if tag == "meta" and values.get("name", "").casefold() == "nextshopcms-language":
            self.cms.append(values.get("content", "").strip())
        if tag == "a" and "lang_act" in values.get("class", "").split() and values.get("href"):
            self.active.append(values["href"])

    def result(self):
        declared = source_language(self.html)
        result = {"language": declared} if declared else {}
        if not self.cms:
            return result
        candidates = {source_language(value) for value in self.cms}
        if None in candidates or len(candidates) != 1:
            raise ValueError("Originalseite besitzt widersprüchliche explizite CMS-Sprachangaben")
        language = next(iter(candidates))
        matching = []
        for target in self.active:
            address = urlsplit(urljoin(self.url, target))
            if (address.scheme, address.netloc) == (urlsplit(self.url).scheme, urlsplit(self.url).netloc) and (
                address.path.rstrip("/").rsplit("/", 1)[-1].casefold() == language.casefold()
            ):
                matching.append(target)
        if declared and declared.casefold() == language.casefold():
            return result
        if not matching or len(matching) != len(self.active):
            raise ValueError("Abweichende Originalsprache benötigt ihre übereinstimmende explizite aktive Sprachauswahl")
        return {
            "language": language,
            "declared_language": declared or "",
            "language_evidence": {"html": self.html, "cms": self.cms, "active_links": matching, "method": "CMS_AND_ACTIVE_LANGUAGE_LINK"},
        }
