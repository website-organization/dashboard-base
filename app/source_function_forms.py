from app.database import database
from app.function_contract_cache import cached_function_contracts
from app.function_contract_failure import contract_failure
from app.function_form_protocol import requested_function_forms
from app.models import WebsiteFormBackend
from app.source_function_inventory import inventory_digest
from app.source_routes import session_bound_media_urls
from app.website_form_language import original_form_language, supported_form_language
from app.website_form_response import messages
from app.website_form_transfer import form_key, form_path, source_fingerprint


def approved_function_form_backend(review):
    identifier = review.get("form_backend_id")
    if identifier is None:
        return None
    backend = database.session.get(WebsiteFormBackend, identifier) if type(identifier) is int else None
    if backend is None or not backend.enabled or backend.source_sha256 != source_fingerprint(review["source"]):
        raise ValueError("Funktionsplanung benötigt den unveränderten freigegebenen Formularserver")
    return backend


def function_form_identity(review):
    backend = approved_function_form_backend(review)
    return {"build_id": backend.build_id, "version": backend.version, "source_sha256": backend.source_sha256} if backend else None


def approved_form_challenge_media(review, page):
    matches = [(form, urls) for form in page.get("forms", []) if (urls := session_bound_media_urls(page, form))]
    if not matches or (backend := approved_function_form_backend(review)) is None:
        return set()
    urls = set()
    for form, media in matches:
        approved = backend.contracts.get(form_key(form))
        if isinstance(approved, dict) and approved.get("form") == form and not form.get("requires_session"):
            urls.update(media)
    return urls


def approved_form_fields(review, backend, form):
    key = form_key(form)
    approved = backend.contracts.get(key)
    if not isinstance(approved, dict) or approved.get("form") != form:
        raise ValueError("Formularprüfung besitzt keinen genau passenden freigegebenen Originalvertrag")
    language = supported_form_language(approved.get("language")) or original_form_language(review["source"], form)
    if language not in messages or not isinstance(form.get("fields"), list) or not 1 <= len(form["fields"]) <= 128:
        raise ValueError("Formularprüfung benötigt eine bekannte Originalsprache und begrenzte Originalfelder")
    return {
        "build_id": backend.build_id,
        "backend_version": backend.version,
        "source_sha256": backend.source_sha256,
        "path": form_path(backend.build_id, key),
        "key": key,
        "fields": form["fields"],
        "language": language,
        "receipt_text": messages[language][1],
    }


def source_function_forms(review, plan, page, findings=None):
    cached = cached_function_contracts(review, plan, page, "forms")
    if cached is not None:
        return cached
    required = requested_function_forms(plan, page)
    if not required:
        return []
    backend = approved_function_form_backend(review)
    if backend is None:
        raise ValueError("Formularprüfung benötigt den freigegebenen unveränderten eigenen Formularserver")
    result = []
    for identifier, selection in required.items():
        try:
            form = selection["source"]
            contract = {"id": identifier, "case_id": selection["case_id"], **approved_form_fields(review, backend, form)}
            result.append({**contract, "contract_sha256": inventory_digest(contract)})
        except (ValueError, KeyError, TypeError, OSError) as error:
            contract_failure(findings, page, "forms", identifier, error)

    return result
