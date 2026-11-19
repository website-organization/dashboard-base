from app.database import database
from app.function_form_protocol import requested_function_forms
from app.models import WebsiteFormBackend
from app.source_function_inventory import inventory_digest
from app.website_form_language import original_form_language, supported_form_language
from app.website_form_response import messages
from app.website_form_transfer import form_key, form_path, source_fingerprint


def function_form_identity(review):
    identifier = review.get("form_backend_id")
    if identifier is None:
        return None
    backend = database.session.get(WebsiteFormBackend, identifier) if type(identifier) is int else None
    if backend is None or not backend.enabled or backend.source_sha256 != source_fingerprint(review["source"]):
        raise ValueError("Funktionsplanung benötigt den unveränderten freigegebenen Formularserver")
    return {"build_id": backend.build_id, "version": backend.version, "source_sha256": backend.source_sha256}


def source_function_forms(review, plan, page):
    required = requested_function_forms(plan, page)
    if not required:
        return []
    identifier = review.get("form_backend_id")
    backend = database.session.get(WebsiteFormBackend, identifier) if type(identifier) is int else None
    if backend is None or not backend.enabled or backend.source_sha256 != source_fingerprint(review["source"]):
        raise ValueError("Formularprüfung benötigt den freigegebenen unveränderten eigenen Formularserver")
    result = []
    for identifier, selection in required.items():
        form = selection["source"]
        key = form_key(form)
        approved = backend.contracts.get(key)
        if not isinstance(approved, dict) or approved.get("form") != form:
            raise ValueError("Formularprüfung besitzt keinen genau passenden freigegebenen Originalvertrag")
        language = supported_form_language(approved.get("language")) or original_form_language(review["source"], form)
        if language not in messages or not isinstance(form.get("fields"), list) or not 1 <= len(form["fields"]) <= 128:
            raise ValueError("Formularprüfung benötigt eine bekannte Originalsprache und begrenzte Originalfelder")
        contract = {
            "id": identifier,
            "case_id": selection["case_id"],
            "build_id": backend.build_id,
            "backend_version": backend.version,
            "source_sha256": backend.source_sha256,
            "path": form_path(backend.build_id, key),
            "key": key,
            "fields": form["fields"],
            "language": language,
            "receipt_text": messages[language][1],
        }
        result.append({**contract, "contract_sha256": inventory_digest(contract)})
    return result
