import html
from html.parser import HTMLParser

from app.source_document import SourceDocument
from app.source_errors import SourceUnavailable
from app.source_text_normalization import normalized_text
from app.source_visibility import void_elements


class CatalogProductDocument(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.document, self.depth = url, None, 0
        self.cards = []

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "div" and "box1" in (values.get("class") or "").split():
            if self.document is not None:
                raise SourceUnavailable("Originalprodukt enthält eine ungeklärte verschachtelte Produktkarte")
            self.document, self.depth = SourceDocument(self.url), 0
        if self.document is not None:
            self.document.feed(self.get_starttag_text())
            self.depth += int(tag not in void_elements)

    def handle_endtag(self, tag):
        if self.document is None:
            return
        self.document.feed("</" + tag + ">")
        self.depth -= int(tag not in void_elements)
        if self.depth == 0:
            self.document.close()
            self.cards.append(self.document.document())
            self.document = None

    def handle_data(self, value):
        if self.document is not None:
            self.document.feed(html.escape(value))


def catalog_products(content, url):
    original, parser = SourceDocument(url), CatalogProductDocument(url)
    original.feed(content)
    original.close()
    parser.feed(content)
    parser.close()
    if parser.document is not None or len(parser.cards) > 32:
        raise SourceUnavailable("Original-Produktkarten sind unvollständig oder zu umfangreich")
    document = original.document()
    for field in ["text", "links"]:
        if [entry for card in parser.cards for entry in card[field]] != document[field]:
            raise SourceUnavailable("Original-Produktantwort enthält ungeklärte Inhalte außerhalb der Produktkarten")
    media = []
    for card in parser.cards:
        for entry in card["media"]:
            if entry not in media:
                media.append(entry)
    if media != document["media"]:
        raise SourceUnavailable("Original-Produktbilder sind nicht vollständig ihren Produktkarten zugeordnet")
    result = []
    for card in parser.cards:
        links, images = card["links"], card["media"]
        if len(links) != 4 or len({link["url"] for link in links}) != 1 or len(images) != 1 or images[0]["kind"] != "img":
            raise SourceUnavailable("Original-Produktkarte benötigt eindeutige Texte, Bild und Detailverweise")
        if links[0]["text"] or any(not link["text"].strip() for link in links[1:]):
            raise SourceUnavailable("Original-Produktkarte besitzt einen ungeklärten Beschriftungsaufbau")
        title, description, action = [link["text"] for link in links[1:]]
        if normalized_text(" ".join(card["text"])) != normalized_text(" ".join([title, description, action])):
            raise SourceUnavailable("Original-Produktkarte enthält weitere noch nicht zugeordnete Informationen")
        result.append({"url": links[0]["url"], "title": title, "description": description, "action": action, "image": images[0]})
    return result


def catalog_group(page, state):
    elements = page["interactive_elements"]
    index, visited, title, letter = state["control"], set(), None, None
    while index is not None:
        if type(index) is not int or not 0 <= index < len(elements) or index in visited:
            raise SourceUnavailable("Original-Anwendungsfall besitzt keine eindeutige Gruppenstruktur")
        visited.add(index)
        element = elements[index]
        classes = element.get("attributes", {}).get("class", "").split()
        if "gruppe" in classes:
            title = element.get("text", "")
        if "letter" in classes:
            letter = element.get("text", "")
        index = element.get("parent")
    if not title or not letter:
        raise SourceUnavailable("Original-Anwendungsfall besitzt keine vollständig erfasste Gruppenbeschriftung")
    return {"title": title, "letter": letter}
