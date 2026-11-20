import hashlib
from email.message import Message

from app.agent_files import website_path
from app.source_catalog_anchors import catalog_original_anchors
from app.source_catalog_contract import catalog_states_valid
from app.source_catalog_products import catalog_group, catalog_products
from app.source_errors import SourceUnavailable
from app.source_original_display import original_placement_bounds
from app.source_routes import page_routes
from app.source_scripts import script_text


def catalog_media_library(media_library):
    result = {}
    for entry in media_library:
        if entry.get("quality") not in {"KEEP", "NATIVE_SIZE", "RESTORE", "REBUILD", "ORIGINAL", "ORIGINAL_SIZE"}:
            continue
        for url in [entry["url"], *entry.get("source_urls", [])]:
            current = result.get(url)
            area = (entry.get("width") or 0) * (entry.get("height") or 0)
            previous = (current.get("width") or 0) * (current.get("height") or 0) if current else -1
            if current is None or area > previous:
                result[url] = entry
    return result


def source_catalog_data(source, page, originals, media_library):
    if not page.get("catalog_states") or not catalog_states_valid(page):
        raise SourceUnavailable("Produktkatalog benötigt vollständig gebundene Originalzustände")
    routes, library = page_routes(source), catalog_media_library(media_library)
    groups, references, decisions = [], {}, []
    contact = next((link for link in page["links"] if link["text"] in {"Kontakt", "Contact", "Contacto", "Контакты"}), None)
    if contact is None or contact["url"] not in routes:
        raise SourceUnavailable("Leere Original-Anwendungsfälle benötigen ein vorhandenes eindeutiges Kontaktziel")
    for state in page["catalog_states"]:
        original = originals.get(state["response_sha256"])
        if not original or hashlib.sha256(original["content"]).hexdigest() != state["response_sha256"]:
            raise SourceUnavailable("Original-Produktantwort fehlt oder wurde nach ihrer Sicherung verändert")
        message = Message()
        message["Content-Type"] = original["content_type"]
        content = script_text(original["content"], message)
        products = catalog_products(content, state["url"])
        prepared = []
        for product in products:
            asset = library.get(product["image"]["url"])
            if not asset or product["url"] not in routes:
                raise SourceUnavailable("Originalprodukt benötigt sein vollständig erfasstes Ziel und vorbereitetes Bild")
            path = website_path(asset["path"], media=True)
            if not path.startswith("assets/") or not asset.get("sha256"):
                raise SourceUnavailable("Produktbild benötigt einen eindeutig vorbereiteten eigenen Medieninhalt")
            references[product["image"]["url"]] = {"path": path, "sha256": asset["sha256"]}
            image = {"src": path, "alt": product["image"]["alt"]}
            if asset.get("quality") == "ORIGINAL_SIZE":
                pages = [index for index, candidate in enumerate(source["pages"]) if candidate.get("url") == page["url"]]
                if len(pages) != 1:
                    raise SourceUnavailable("Produktbild benötigt eine eindeutige gesicherte Originalseite")
                width, height = original_placement_bounds(asset.get("original_display"), pages[0])
                image.update(maxWidth=width, maxHeight=height)
            prepared.append(
                {
                    "href": routes[product["url"]],
                    "title": product["title"],
                    "description": product["description"],
                    "action": product["action"],
                    "image": image,
                }
            )
        group = catalog_group(page, state)
        if not groups or any(groups[-1][key] != value for key, value in group.items()):
            groups.append({**group, "entries": []})
        groups[-1]["entries"].append(
            {"id": state["id"], "label": state["label"], "anchors": catalog_original_anchors(page, state), "products": prepared}
        )
        if not products:
            decisions.append(
                {
                    "source_state": state["id"],
                    "decision": "REPLACE",
                    "reason": "Originalabfrage liefert keine Produkte oder weitere Informationen",
                    "replacement": "Vorhandenes Kontaktziel statt leerer Ergebnisfläche",
                    "target": routes[contact["url"]],
                }
            )
    return {
        "groups": groups,
        "contact": {"href": routes[contact["url"]], "label": contact["text"]},
    }, {"media": references, "decisions": decisions}
