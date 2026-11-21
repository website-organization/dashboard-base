from app.source_function_forms import approved_form_fields, approved_function_form_backend
from app.website_form_response import messages
from app.website_form_transfer import form_key


def planning_form_materials(review):
    backend = approved_function_form_backend(review)
    if backend is None:
        return {"form_backend": None}
    identity = {"build_id": backend.build_id, "version": backend.version, "source_sha256": backend.source_sha256}
    if not backend.preview_recipient or not backend.preview_recipient.strip():
        raise ValueError("Der freigegebene Formularserver benötigt seinen eingerichteten Vorschauempfänger")
    contracts, covered = {}, set()
    for index, page in enumerate(review["source"]["pages"]):
        for position, form in enumerate(page.get("forms", [])):
            key = form_key(form)
            if key not in backend.contracts:
                continue
            contract = approved_form_fields(review, backend, form)
            action = contract["path"]
            contracts.setdefault(str(index), []).append(
                {
                    "form_id": f"p{index}:form{position}",
                    "action": action,
                    "method": "POST",
                    "encoding": "application/x-www-form-urlencoded",
                    "fields": contract["fields"],
                    "language": contract["language"],
                    "challenge_image": action + "/challenge.png",
                    "challenge_field": "f_sicherheitscode",
                    "receipt_after_303": action + "/receipt/{nonce}",
                    "receipt_text": contract["receipt_text"],
                    "invalid_text": messages[contract["language"]][2],
                }
            )
            covered.add(key)
    if covered != set(backend.contracts):
        raise ValueError("Freigegebener Formularserver enthält einen im Original nicht gebundenen Formularvertrag")
    return {"form_backend": identity, "preview_form_contracts": contracts}


def scope_form_materials(selected, original, page_index):
    contracts = selected.pop("preview_form_contracts", {})
    if page_index is not None and not original.get("forms"):
        selected["form_backend"] = None
    entries = [item for page in contracts.values() for item in page] if page_index is None else contracts.get(str(page_index), [])
    if entries:
        delivery_scope = "Geschützte Vorschau mit freigegebenem Testempfänger. Für die Livewebsite ist eine eigene Empfängerfreigabe erforderlich."
        selected["preview_form_service"] = {
            "forms": entries,
            "challenge": "GET challenge_image auf demselben Vorschauhost lädt das PNG und setzt das an Sitzung und Formular gebundene Cookie.",
            "submission": "Originalfelder und challenge_field an action senden. Der Dienst prüft Pflichtfelder, Optionen, E-Mail und Code.",
            "failure": "Bei ungültigen Angaben antwortet der Dienst mit HTTP 400 und dem lokalisierten Fehlertext. Keine Nachricht wird eingereiht.",
            "success": "Nachricht speichern, Zustellung an den eingerichteten Vorschauempfänger einreihen und mit HTTP 303 zur Quittung leiten.",
            "receipt": "GET auf das Ziel der 303-Antwort liefert die lokalisierte Bestätigung. Die Quittung bestätigt die Entgegennahme.",
            "delivery_scope": delivery_scope,
            "preview_acceptance": (
                "Prüfe die vollständige Besucherfunktion mit dem freigegebenen Vorschauempfänger. "
                "Die spätere Live-Empfängerfreigabe als Veröffentlichungsvoraussetzung dokumentieren. "
                "In blockers gehören nur fehlende Voraussetzungen dieser Vorschau."
            ),
        }
