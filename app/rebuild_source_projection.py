import copy
from collections import Counter, defaultdict
from urllib.parse import quote, urljoin, urlsplit

from app.source_function_inventory import control_requires_case, inventory_digest
from app.source_rendered_form_projection import include_rendered_forms
from app.source_state_projection import mark_conditional_original_information, projected_original_media
from app.source_text_normalization import normalized_text


def projected_control_key(element, base):
    names = {"id", "name", "type", "href", "src", "action", "method", "role", "controls", "data"}
    attributes = {key: value for key, value in element["attributes"].items() if key in names or key.startswith(("on", "aria-", "data-"))}
    for name in {"href", "src", "action", "data"} & set(attributes):
        attributes[name] = quote(urljoin(base, attributes[name]), safe=":/?#[]@!$&'()*+,;=%")
    return inventory_digest({"tag": element["tag"], "attributes": attributes})


def native_original_projection(source, catalogue):
    values, pages, issues = {}, {}, []
    rendered = defaultdict(list)
    for item in catalogue["items"]:
        by_page = defaultdict(list)
        for origin in item["origins"]:
            if origin["collection"] == "rendered":
                by_page[origin["page"]].append((origin["width"] != 1440, origin.get("position", -1)))
        for index, origins in by_page.items():
            rendered[index].append((min(origins), item))
    for index, page in enumerate(source["pages"]):
        raw_text = normalized_text(" ".join(page["text"]))
        links = {entry["url"] for entry in page["links"]}
        media = {entry["url"] for entry in page["media"]}
        controls = Counter(projected_control_key(entry, page["url"]) for entry in page["interactive_elements"])
        selected = {"text": [], "links": [], "media": [], "interactive_elements": []}
        for _, item in sorted(rendered[index], key=lambda entry: (entry[0], entry[1]["id"])):
            kind, value, field = item["kind"], item["source"], None
            if kind == "TEXT" and normalized_text(value) not in raw_text:
                field, raw_text = "text", raw_text + " " + normalized_text(value)
            elif kind == "LINK" and value["url"] not in links and urlsplit(value["url"]).scheme in {"http", "https", "mailto", "tel"}:
                field = "links"
                links.add(value["url"])
            elif kind == "RENDERED_MEDIA" and value["url"] not in media and urlsplit(value["url"]).scheme in {"http", "https"}:
                field = "media"
                media.add(value["url"])
            elif kind == "RENDERED_CONTROL":
                element = {**value, "parent": None}
                key = projected_control_key(element, page["url"])
                if controls[key]:
                    controls[key] -= 1
                else:
                    if element["tag"] in {"form", "input", "select", "textarea"}:
                        issues.append(
                            {
                                "page": index,
                                "id": item["id"],
                                "reason": "Zusätzliches Originalformularfeld benötigt seinen vollständigen Formularvertrag.",
                            }
                        )
                    if control_requires_case(element, 0, [element]):
                        field = "interactive_elements"
            if field:
                values[item["id"]] = {"kind": kind, "source": value}
                selected[field].append(item["id"])
        pages[str(index)] = selected
    return mark_conditional_original_information(
        catalogue,
        include_rendered_forms(
            source,
            catalogue,
            {
                "source_sha256": inventory_digest(source),
                "catalogue_sha256": inventory_digest(catalogue),
                "values": values,
                "pages": pages,
                "issues": issues,
            },
        ),
    )


def apply_original_projection(source, projection):
    if projection.get("source_sha256") != inventory_digest(source):
        raise ValueError("Gerenderte Originalergänzungen gehören zu einem anderen Rohbestand")
    expected = {str(index) for index in range(len(source["pages"]))}
    if set(projection.get("pages", {})) != expected or not isinstance(projection.get("values"), dict):
        raise ValueError("Gerenderte Originalergänzungen enthalten fehlende oder fremde Originalseiten")
    projected = copy.deepcopy(source)
    targets = projection.get("target_paths")
    if targets is not None and set(targets) != expected:
        raise ValueError("Geplante Linkzuordnung enthält fehlende oder fremde Originalseiten")
    for index, page in enumerate(projected["pages"]):
        if targets is not None:
            page["target_path"] = targets[str(index)]
        if texts := projection.get("runtime_texts", {}).get(str(index)):
            page["observed_state_texts"] = list(texts)
        conditional = set(projection.get("conditional_media", {}).get(str(index), []))
        page["media"] = [{**entry, "initially_hidden": True} if entry["url"] in conditional else entry for entry in page["media"]]
        selections = projection["pages"][str(index)]
        if not {"text", "links", "media", "interactive_elements"} <= set(selections) <= {"text", "links", "media", "interactive_elements", "forms"}:
            raise ValueError("Gerenderte Originalergänzungen benötigen alle Inhaltssparten")
        references, form_references = {}, {}
        for field, identifiers in selections.items():
            if not isinstance(identifiers, list) or len(set(identifiers)) != len(identifiers):
                raise ValueError("Gerenderte Originalergänzungen enthalten doppelte oder ungültige Positionen")
            for identifier in identifiers:
                value = projection["values"][identifier]
                expected_kind = {
                    "text": "TEXT",
                    "links": "LINK",
                    "media": "RENDERED_MEDIA",
                    "interactive_elements": "RENDERED_CONTROL",
                    "forms": "FORM",
                }[field]
                if value["kind"] != expected_kind:
                    raise ValueError("Gerenderte Originalergänzung besitzt eine andere Inhaltsart")
                entry = value["source"]
                if field == "media":
                    entry = projected_original_media(value, index)
                elif field == "interactive_elements":
                    entry = {**entry, "parent": None}
                    references[str(len(page[field]))] = identifier
                elif field == "forms":
                    form_references[str(len(page[field]))] = identifier
                page[field].append(copy.deepcopy(entry))
        if form_references:
            page["rendered_form_positions"] = form_references
        if references:
            page["rendered_control_positions"] = references
    return projected


def planned_original_source(review):
    if review.get("independent_website"):
        prepared = review.get("project_generation_source")
        if not prepared:
            return review["source"]
        if prepared["round"] != review["pipeline"]["round"] or prepared["source_sha256"] != inventory_digest(review["source"]):
            raise ValueError("Umsetzungsdaten benötigen die Erfassung derselben Schleife")
        return prepared["source"]
    plan = review.get("rebuild_plan", {})
    if plan.get("status") not in {"APPROVED", "PLANNED"}:
        return review["source"]
    projection = plan.get("projection", {})
    if plan.get("projection_sha256") != inventory_digest(projection):
        raise ValueError("Freigegebene Originalergänzungen wurden nach der Nachbauplanung verändert")
    source = apply_original_projection(review["source"], projection)
    if plan.get("generation_source_sha256") != inventory_digest(source):
        raise ValueError("Freigegebene Generierungsquelle stimmt nicht mehr mit dem Nachbauplan überein")
    return source
