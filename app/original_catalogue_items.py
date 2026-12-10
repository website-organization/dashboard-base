from app.source_audit_reconciliation import observed_anchor_targets
from app.source_function_inventory import inventory_digest
from app.source_rendered_forms import catalogue_rendered_forms

source_collections = {"text": "TEXT", "links": "LINK", "media": "MEDIA", "forms": "FORM", "interactive_elements": "ELEMENT", "scripts": "SCRIPT"}
rendered_collections = {"texts": "TEXT", "links": "LINK", "media": "RENDERED_MEDIA", "controls": "RENDERED_CONTROL", "frames": "FRAME"}


class OriginalCatalogue:
    def __init__(self):
        self.items = {}
        self.references = 0

    def add(self, kind, value, origin):
        digest = inventory_digest({"kind": kind, "source": value})
        identifier = kind.casefold().replace("_", "-") + "-" + digest
        item = self.items.setdefault(identifier, {"id": identifier, "kind": kind, "source": value, "origins": []})
        if item["kind"] != kind or item["source"] != value:
            raise ValueError("Originalposition besitzt widersprüchliche Inhalte unter derselben Kennung")
        if origin in item["origins"]:
            raise ValueError("Originalposition wurde an derselben Herkunftsstelle mehrfach inventarisiert")
        self.references += 1
        if self.references > 1000000 or len(self.items) > 200000:
            raise ValueError("Originalpositionsbestand überschreitet seine begrenzte Menge")
        item["origins"].append(origin)
        return identifier

    def source_page(self, page, index):
        excluded = {*source_collections, "catalog_states", "panoramas", "embedded_maps", "embedded_map_assets"}
        metadata = {key: value for key, value in page.items() if key not in excluded}
        self.add("DOCUMENT", metadata, {"page": index, "collection": "source", "field": "document"})
        for field, kind in source_collections.items():
            for position, value in enumerate(page.get(field, [])):
                self.add(kind, value, {"page": index, "collection": "source", "field": field, "position": position})
        for position, state in enumerate(page.get("catalog_states", [])):
            origin = {"page": index, "collection": "source", "field": "catalog_states", "position": position}
            metadata = {key: value for key, value in state.items() if key not in {"text", "links", "media"}}
            self.add("CATALOG_STATE", metadata, origin)
            for field in ["text", "links", "media"]:
                for child, value in enumerate(state[field]):
                    self.add(source_collections[field], value, {**origin, "path": [field, child]})
        for position, tour in enumerate(page.get("panoramas", [])):
            origin = {"page": index, "collection": "source", "field": "panoramas", "position": position}
            self.add("PANORAMA", {key: value for key, value in tour.items() if key != "scenes"}, origin)
            for child, scene in enumerate(tour["scenes"]):
                self.add("PANORAMA_SCENE", scene, {**origin, "path": ["scenes", child]})
        for position, value in enumerate(page.get("embedded_maps", [])):
            origin = {"page": index, "collection": "source", "field": "embedded_maps", "position": position, "control": value["control"]}
            self.add("EMBEDDED_MAP", {key: item for key, item in value.items() if key not in {"control", "layers"}}, origin)
            for layer_index, layer in enumerate(value["layers"]):
                metadata = {**layer, "data": {key: item for key, item in layer["data"].items() if key != "features"}}
                self.add("MAP_LAYER", metadata, {**origin, "path": ["layers", layer_index]})
                for feature_index, feature in enumerate(layer["data"]["features"]):
                    self.add("MAP_FEATURE", feature, {**origin, "path": ["layers", layer_index, "features", feature_index]})
        for position, value in enumerate(page.get("embedded_map_assets", [])):
            origin = {"page": index, "collection": "source", "field": "embedded_map_assets", "position": position}
            self.add("MAP_ASSET", value, origin)

    def source_inventory(self, source):
        self.add(
            "SOURCE",
            {key: value for key, value in source.items() if key not in {"pages", "unavailable_pages"}},
            {"page": None, "collection": "source", "field": "inventory"},
        )
        for position, value in enumerate(source.get("unavailable_pages", [])):
            self.add("UNAVAILABLE_DOCUMENT", value, {"page": None, "collection": "source", "field": "unavailable_pages", "position": position})

    def rendered_view(self, page, width, document, url=None):
        self.add(
            "RENDERED_DOCUMENT",
            {"title": document["title"], "language": document["language"]},
            {"page": page, "collection": "rendered", "width": width, "field": "document"},
        )
        targets = observed_anchor_targets(document)
        for field, kind in rendered_collections.items():
            for position, value in enumerate(document[field]):
                if field == "controls" and position in targets and targets[position] != value["attributes"]["href"]:
                    value = {**value, "original_href": value["attributes"]["href"], "attributes": {**value["attributes"], "href": targets[position]}}
                self.add(kind, value, {"page": page, "collection": "rendered", "width": width, "field": field, "position": position})

        if "forms" in document:
            if not url:
                raise ValueError("Gerenderte Formularverträge benötigen ihre tatsächliche Originalseitenadresse")
            catalogue_rendered_forms(self, page, width, document, url)

    def finding(self, page, position, value):
        original = {key: entry for key, entry in value.items() if key not in {"width", "id"}}
        self.add("FINDING", original, {"page": page, "collection": "findings", "width": value["width"], "position": position})

    def resource(self, entry, response):
        value = {"resource_id": entry["id"], "url": entry["url"], "response": response}
        for page, references in entry["references"].items():
            self.add("RESOURCE", value, {"page": int(page), "collection": "resources", "references": references})

    def result(self):
        values = sorted(self.items.values(), key=lambda entry: entry["id"])
        return {"policy": 1, "status": "CAPTURED_NOT_AUDITED", "items": values, "references": self.references}
