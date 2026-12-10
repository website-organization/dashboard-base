from collections import Counter
from urllib.parse import urldefrag, urlsplit

from app.source_document import SourceDocument

field_tags = {"input", "select", "textarea", "button", "option"}


def field_identity(element):
    attributes = element.get("attributes", {})
    return element["tag"], *(attributes.get(name, "").casefold() if name == "type" else attributes.get(name, "") for name in ("id", "name", "type"))


def validated_rendered_forms(document, url):
    snapshots, controls = document.get("forms", []), document["controls"]
    if not isinstance(snapshots, list) or len(snapshots) > 128:
        raise ValueError("Gerenderte Formulare benötigen einen begrenzten vollständigen Vertragsbestand")
    result, known, size = [], set(), 0
    for snapshot in snapshots:
        fields = {"control", "controls", "markup", "private_values_removed"}
        if not isinstance(snapshot, dict) or not fields <= set(snapshot) <= fields | {"base_url"}:
            raise ValueError("Gerendertes Formular benötigt seine vollständige eigene DOM-Zuordnung")
        index, members, markup = snapshot["control"], snapshot["controls"], snapshot["markup"]
        if type(index) is not int or not 0 <= index < len(controls) or controls[index]["tag"] != "form" or index in known:
            raise ValueError("Formularvertrag gehört zu keinem eindeutigen beobachteten Formular")
        if (
            not isinstance(members, list)
            or not members
            or any(type(member) is not int or not 0 <= member < len(controls) for member in members)
            or len(set(members)) != len(members)
            or index not in members
            or any(controls[member]["tag"] == "form" and member != index for member in members)
            or snapshot["private_values_removed"] is not True
        ):
            raise ValueError("Formularvertrag benötigt seine tatsächlichen Felder ohne private Formularwerte")
        if not isinstance(markup, str) or not 0 < len(markup) <= 262144:
            raise ValueError("Gerenderter Formularvertrag überschreitet seine Einzelgrenze")
        size += len(markup)
        if size > 8388608:
            raise ValueError("Gerenderte Formularverträge überschreiten ihre gemeinsame Grenze")
        base_url = snapshot.get("base_url", url)
        if not isinstance(base_url, str) or len(base_url) > 4096 or urlsplit(base_url).scheme not in {"http", "https"}:
            raise ValueError("Gerenderter Formularvertrag benötigt seine tatsächliche öffentliche Basisadresse")
        parser = SourceDocument(base_url)
        parser.feed(markup)
        parser.close()
        captured = parser.document()
        if len(captured["forms"]) != 1:
            raise ValueError("Ein gerenderter Formularvertrag muss genau ein vollständiges Formular beschreiben")
        native = next((entry for entry in captured["interactive_elements"] if entry["tag"] == "form"), None)
        if native is None or native.get("attributes", {}).get("id", "") != controls[index]["attributes"].get("id", ""):
            raise ValueError("Formularvertrag besitzt eine andere beobachtete Formularkennung")
        form = captured["forms"][0]
        attributes = controls[index]["attributes"]
        method = attributes.get("method", "get").lower()
        method = method if method in {"get", "post", "dialog"} else "get"
        action = parser.address(attributes["action"]) if attributes.get("action") else url
        expected_action = urlsplit(urldefrag(action or "")[0])
        actual_action = urlsplit(urldefrag(form["action"] or "")[0])
        expected_action = expected_action._replace(path=expected_action.path or "/")
        actual_action = actual_action._replace(path=actual_action.path or "/")
        if method != form["method"] or expected_action != actual_action:
            raise ValueError("Formularvertrag verändert die beobachtete Methode oder das tatsächliche Ziel")
        expected = Counter(field_identity(entry) for entry in captured["interactive_elements"] if entry["tag"] in field_tags)
        actual = Counter(field_identity(controls[member]) for member in members if controls[member]["tag"] in field_tags)
        if expected != actual:
            raise ValueError("Gerenderter Formularvertrag erhält nicht alle tatsächlich beobachteten Formularfelder")
        known.add(index)
        result.append({"form": captured["forms"][0], "control": index, "controls": members})
    return result


def catalogue_rendered_forms(catalogue, page, width, document, url):
    for position, record in enumerate(validated_rendered_forms(document, url)):
        catalogue.add(
            "FORM",
            record["form"],
            {"page": page, "collection": "rendered", "width": width, "field": "forms", "position": position, "controls": record["controls"]},
        )
