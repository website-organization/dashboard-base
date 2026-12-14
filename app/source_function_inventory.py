import hashlib
import json
from urllib.parse import urldefrag

from app.source_catalog_contract import catalog_states_valid, missing_catalog_states
from app.source_download_urls import source_download_control
from app.source_embeds import missing_embedded_documents
from app.source_maps import original_maps
from app.source_routes import page_routes
from app.source_umap_contract import missing_umap_maps

interactive_roles = {"button", "tab", "checkbox", "radio", "switch", "slider", "combobox", "menuitem", "treeitem", "searchbox"}
interactive_tags = {"button", "input", "select", "textarea", "details", "frame", "iframe", "object", "embed", "audio", "video", "canvas"}
interactive_data = {"data-action", "data-toggle", "data-filter", "data-target", "data-tab", "data-slide", "data-controller"}


def inventory_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def form_owned(index, elements):
    visited = set()
    while index is not None:
        if type(index) is not int or index < 0 or index >= len(elements) or index in visited:
            raise ValueError("Originalelement besitzt keine gültige eindeutige Elternstruktur")
        visited.add(index)
        element = elements[index]
        if element["tag"] == "form" or element.get("attributes", {}).get("form"):
            return True
        index = element.get("parent")
    return False


def control_requires_case(element, index, elements):
    tag, attributes = element["tag"], element.get("attributes", {})
    events = any(name.startswith("on") for name in attributes)
    lightbox = tag == "a" and any(value.startswith("lightbox") for value in attributes.get("rel", "").lower().split())
    scripted_link = tag == "a" and attributes.get("href", "").lstrip().casefold().startswith("javascript:")
    if source_download_control(element) or lightbox or scripted_link:
        return True
    if tag in {"form", "summary", "option", "label", "output"}:
        return events and tag != "form"
    if tag in {"input", "select", "textarea", "button"} and not events and form_owned(index, elements):
        return False
    return tag in interactive_tags or events or attributes.get("role") in interactive_roles or bool(interactive_data & set(attributes))


def source_function_inventory(source):
    routes = page_routes(source)
    scripts = {
        entry["url"]: entry["text"]
        for page in source["pages"]
        for entry in page.get("scripts", [])
        if entry.get("url") and isinstance(entry.get("text"), str)
    }
    pages = []
    for page_index, page in enumerate(source["pages"]):
        capabilities = []
        for index, form in enumerate(page.get("forms", [])):
            capabilities.append({"id": f"p{page_index}:form{index}", "kind": "FORM", "source": form})
        elements = page.get("interactive_elements", [])
        states = (page.get("catalog_states") or []) if catalog_states_valid(page) else []
        catalog_states = {state["control"]: state for state in states}
        for index, element in enumerate(elements):
            if control_requires_case(element, index, elements):
                description = element
                if index in catalog_states:
                    description = {**element, "catalog_state": catalog_states[index]}
                if element["tag"] in {"frame", "iframe", "object", "embed"}:
                    address = element.get("attributes", {}).get("src") or element.get("attributes", {}).get("data", "")
                    description = {**element, "embedded_path": routes.get(urldefrag(address)[0])}
                    embedded = next((entry for entry in page.get("embedded_maps", []) if entry["control"] == index), None)
                    if embedded:
                        description["original_map"] = embedded
                capabilities.append({"id": f"p{page_index}:control{index}", "kind": "CONTROL", "source": description})
        for index, entry in enumerate(page.get("scripts", [])):
            text = entry.get("text")
            resolved = {"url": entry.get("url"), "text": text if text is not None else scripts.get(entry.get("url"))}
            resolved["external"] = entry.get("external", False)
            capabilities.append({"id": f"p{page_index}:script{index}", "kind": "SCRIPT", "source": resolved})
        for index, tour in enumerate(page.get("panoramas", [])):
            capabilities.append({"id": f"p{page_index}:panorama{index}", "kind": "PANORAMA", "source": tour})
        maps = [
            {"id": f"p{page_index}:script{entry['script_index']}", "dependency_id": f"p{page_index}:script{entry['dependency_index']}", **entry}
            for entry in original_maps(page)
        ]
        pages.append({"path": routes[page["url"]], "source_page": page_index, "capabilities": capabilities, **({"maps": maps} if maps else {})})
    missing = missing_embedded_documents(source, routes)
    catalog_missing = missing_catalog_states(source)
    maps_missing = missing_umap_maps(source)
    return {
        "policy": 1,
        "capture_complete": all(page.get("behavior_version") == 3 for page in source["pages"])
        and not missing
        and not catalog_missing
        and not maps_missing,
        "missing_embedded_documents": missing,
        "missing_catalog_states": catalog_missing,
        "missing_embedded_maps": maps_missing,
        "source_sha256": inventory_digest(source),
        "pages": pages,
    }
