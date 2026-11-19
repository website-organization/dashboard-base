from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.models import AuditLog, WebsiteBuild, WebsiteFormBackend
from app.source_routes import session_bound_media, unsupported_functions
from app.website_form_language import original_form_language
from app.website_form_transfer import form_key, source_fingerprint


def inherit_form_backend(progress):
    source = progress.state["source"]
    if progress.state.get("form_backend_id") is not None or not unsupported_functions(source):
        return
    required = {}
    for page in source["pages"]:
        for form in page["forms"]:
            if form.get("requires_session"):
                return
            if session_bound_media(page, form):
                required[form_key(form)] = form
    if not required or not source.get("source_url"):
        return
    current = database.session.get(WebsiteBuild, progress.build_id)
    previous = database.session.scalar(
        select(WebsiteFormBackend)
        .join(WebsiteBuild, WebsiteBuild.id == WebsiteFormBackend.build_id)
        .where(
            WebsiteBuild.customer_id == current.customer_id,
            WebsiteBuild.id != current.id,
            WebsiteBuild.review["source"]["source_url"].astext == source["source_url"],
            WebsiteBuild.review["form_backend_id"].as_integer() == WebsiteBuild.id,
        )
        .order_by(WebsiteBuild.id.desc())
        .limit(1)
    )
    if previous is None or not previous.enabled or set(required) != set(previous.contracts):
        return
    if any(previous.contracts[key].get("form") != form for key, form in required.items()):
        return
    identifier = previous.build_id
    progress.verify(lock=True)
    previous = database.session.get(WebsiteFormBackend, identifier, with_for_update=True, populate_existing=True)
    if previous is None or not previous.enabled or set(required) != set(previous.contracts):
        return
    if any(previous.contracts[key].get("form") != form for key, form in required.items()):
        return
    recipient, contracts = previous.preview_recipient, deepcopy(previous.contracts)
    for contract in contracts.values():
        if language := original_form_language(source, contract["form"]):
            contract["language"] = language
    if database.session.get(WebsiteFormBackend, progress.build_id) is not None:
        return
    database.session.add(
        WebsiteFormBackend(
            build_id=progress.build_id,
            source_sha256=source_fingerprint(source),
            contracts=contracts,
            preview_recipient=recipient,
            enabled=True,
            version=1,
        )
    )
    database.session.add(AuditLog(action="INHERIT_APPROVED_FORM_BACKEND", entity=f"build:{progress.build_id}:from:{identifier}"))
    progress.save("SOURCE_FORMS_READY", form_backend_id=progress.build_id, form_backend_source_build=identifier)
