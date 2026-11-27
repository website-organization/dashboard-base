from app.function_catalog_protocol import requested_function_catalogs
from app.function_contract_cache import cached_function_contracts
from app.source_catalog_data import source_catalog_data
from app.source_catalog_display import load_catalog_display_positions
from app.source_catalog_preparation import read_catalog_originals
from app.source_errors import SourceUnavailable
from app.source_function_inventory import inventory_digest


def source_function_catalogs(review, plan, page, build_id):
    cached = cached_function_contracts(review, plan, page, "catalogs")
    if cached is not None:
        return cached
    required = requested_function_catalogs(plan, page)
    if not required:
        return []
    original = review["source"]["pages"][page["source_page"]]
    library = review.get("media_library", [])
    try:
        positions = load_catalog_display_positions(review, build_id)
        originals = read_catalog_originals(review, build_id)
        catalog, _ = source_catalog_data(review["source"], original, originals, library, positions)
    except SourceUnavailable as error:
        raise ValueError("Original-Katalogvertrag ist noch unvollständig: " + str(error)) from error
    identity = inventory_digest({"policy": 1, "states": original["catalog_states"], "catalog": catalog})
    bindings = [binding for binding in review.get("catalog_bindings", []) if binding["source_page"] == page["source_page"]]
    if positions is not None and len(bindings) == 1 and bindings[0]["source_sha256"] != identity:
        previous, _ = source_catalog_data(review["source"], original, originals, library)
        identity = inventory_digest({"policy": 1, "states": original["catalog_states"], "catalog": previous})
    if len(bindings) != 1 or bindings[0]["source_sha256"] != identity or bindings[0]["page"] != page["path"]:
        raise ValueError("Katalogprüfung benötigt die aktuellen gesicherten Originaldaten und ihre vorbereiteten Module")
    identifier, selection = next(iter(required.items()))
    if selection["selector"] != bindings[0]["mount_selector"]:
        raise ValueError("Katalogprüfung muss den eigenen eindeutig vorbereiteten Katalog bedienen")
    media = {entry["path"]: entry for entry in library}
    states = {state["id"]: state for state in original["catalog_states"]}
    entries = []
    for group in catalog["groups"]:
        for entry in group["entries"]:
            products = []
            for product in entry["products"]:
                image = media[product["image"]["src"]]
                if any(type(image.get(key)) is not int or image[key] < 1 for key in ["width", "height"]):
                    raise ValueError("Original-Katalogbild benötigt seine tatsächlichen vorbereiteten Pixelmaße")
                bounds = {}
                if image.get("quality") == "ORIGINAL_SIZE":
                    desktop = [product["image"]["maxWidth"], product["image"]["maxHeight"]]
                    bounds["viewport_limits"] = {"390": product["image"].get("mobileSize", desktop), "1440": desktop}
                products.append(
                    {
                        **{key: product[key] for key in ["title", "description", "action"]},
                        "path": product["href"],
                        "image": {
                            "sha256": image["sha256"],
                            "width": image["width"],
                            "height": image["height"],
                            "alt": product["image"]["alt"] or product["title"],
                            **bounds,
                        },
                    }
                )
            state = states[entry["id"]]
            entries.append(
                {
                    "id": entry["id"],
                    "label": entry["label"],
                    "anchors": entry["anchors"],
                    "letter": group["letter"],
                    "group": group["title"],
                    "response_sha256": state["response_sha256"],
                    "texts": state["text"],
                    "products": products,
                }
            )
    contract = {
        "id": identifier,
        "case_id": selection["case_id"],
        "selector": selection["selector"],
        "source_sha256": inventory_digest(original),
        "entries": entries,
        "contact": catalog["contact"],
    }
    return [{**contract, "contract_sha256": inventory_digest(contract)}]
