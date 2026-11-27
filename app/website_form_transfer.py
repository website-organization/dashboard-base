from copy import deepcopy
import hashlib
import json

from app.database import database
from app.models import WebsiteFormBackend
from app.rebuild_source_projection import planned_original_source
from app.source_preservation import SourceFunctionUnavailable, form_signature
from app.source_routes import session_bound_media


def source_fingerprint(source):
    return hashlib.sha256(json.dumps(source, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def form_key(form):
    return hashlib.sha256(form_signature(form).encode()).hexdigest()


def form_path(build_id, key):
    return f"/__forms/{build_id}/{key}"


def transferred_source(progress, projected=True):
    original = progress.state["source"]
    projected = planned_original_source(progress.state) if projected else original
    identifier = progress.state.get("form_backend_id")
    if identifier is None:
        return projected
    backend = database.session.get(WebsiteFormBackend, identifier)
    if not backend or backend.build_id != progress.build_id or not backend.enabled or backend.source_sha256 != source_fingerprint(original):
        raise SourceFunctionUnavailable("Freigegebene Übernahme der Formularfunktion fehlt oder wurde geändert")
    source, transferred = deepcopy(projected), set()
    for page in source["pages"]:
        for form in page["forms"]:
            key = form_key(form)
            if key not in backend.contracts:
                continue
            if form.get("requires_session") or not session_bound_media(page, form) or backend.contracts[key]["form"] != form:
                raise SourceFunctionUnavailable("Formularfreigabe passt nicht zur ursprünglichen Serverfunktion")
            form["action"] = "https://website.invalid" + form_path(backend.build_id, key)
            transferred.add(key)
    if transferred != set(backend.contracts):
        raise SourceFunctionUnavailable("Formularfreigabe ist nicht vollständig an die Quelle gebunden")
    return source
