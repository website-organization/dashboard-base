from urllib.parse import urljoin

from app.source_navigation_literal import original_document_base
from app.source_original_display import original_placement_bounds

language_names = {"de": "Deutsch", "en": "English", "ru": "Русский", "es": "Español", "fr": "Français"}


def original_interaction_image(asset, page_index, alt):
    if asset.get("quality") == "ORIGINAL_SIZE":
        maximum = original_placement_bounds(asset.get("original_display"), page_index)
    else:
        maximum = asset["width"], asset["height"]
    values = [asset["width"], asset["height"], *maximum]
    if not asset.get("sha256") or any(type(value) is not int or not 0 < value <= 100000 for value in values):
        raise ValueError("Ursprüngliche Bediengrafik benötigt ihre vollständig vorbereiteten eigenen Maße")
    return {"src": asset["path"], "alt": alt, "width": values[0], "height": values[1], "maxWidth": values[2], "maxHeight": values[3]}


def navigation_languages(source, page_index, library, active_language=None):
    page = source["pages"][page_index]
    languages = {url: entry.get("language") for entry in source["pages"] for url in [entry["url"], *entry.get("aliases", [])]}
    labels = {}
    elements = page["interactive_elements"]
    active_labels = {
        entry["text"].strip() for entry in elements if "lang_act" in entry["attributes"].get("class", "").split() and entry["text"].strip()
    }
    if len(active_labels) > 1:
        raise ValueError("Original-Sprachwahl besitzt widersprüchliche tatsächlich beschriftete aktive Sprachen")
    if active_labels:
        labels[active_language or page.get("language")] = next(iter(active_labels))
    result, seen, media = [], set(), {}
    for index, element in enumerate(elements):
        if element["tag"] != "a" or not element["attributes"].get("href"):
            continue
        parent, parents = element.get("parent"), set()
        inside = False
        while parent is not None:
            if type(parent) is not int or not 0 <= parent < len(elements) or parent in parents:
                raise ValueError("Original-Sprachwahl besitzt keine eindeutige tatsächliche Elternstruktur")
            parents.add(parent)
            ancestor = elements[parent]
            inside |= any(value.startswith("langmenu") for value in ancestor["attributes"].get("class", "").split())
            parent = ancestor.get("parent")
        if not inside:
            continue
        address = urljoin(original_document_base(page), element["attributes"]["href"])
        language = languages.get(address)
        if language not in language_names:
            raise ValueError("Original-Sprachwahl enthält eine noch nicht vollständig gebundene Zielsprache")
        if element["text"].strip():
            labels[language] = element["text"].strip()
        if language in seen:
            continue
        seen.add(language)
        link = {"id": "language-" + language, "language": language, "label": language_names[language], "href": address}
        images = [entry for entry in elements if entry.get("parent") == index and entry["tag"] == "img"]
        if len(images) > 1:
            raise ValueError("Original-Sprachwahl benötigt ihre vollständigen zugeordneten Grafiken")
        if images:
            url = urljoin(original_document_base(page), images[0]["attributes"]["src"])
            asset = library.get(url)
            if not asset:
                raise ValueError("Original-Sprachwahl benötigt ihre eigene vorbereitete Originalgrafik")
            media[asset["path"]] = asset
            link["image"] = original_interaction_image(asset, page_index, "")
        result.append(link)
    for entry in result:
        entry["label"] = labels.get(entry["language"], entry["label"])
    return result, list(media.values())
