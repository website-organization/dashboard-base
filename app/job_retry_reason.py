from sqlalchemy import select

from app.database import database
from app.job_cleanup_request import cleanup_pending
from app.job_descriptions import failure_description, kind_labels
from app.job_retry import build_retry_blocker
from app.models import Customer, Domain, Target, UpdateRequest, WebsiteBuild
from app.website_job_payload import valid_website_payload


def retry_blocked_reason(job):
    if job.status == "COMPLETED":
        return "Die Erstellung ist abgeschlossen. Einzelne Phasen können über Erneut versuchen neu gestartet werden."
    if job.status != "FAILED":
        return "Nur fehlgeschlagene Aufträge können erneut gestartet werden."
    if job.wait_reason in {"DELETE_REQUESTED", "DELETE_FAILED"}:
        return "Der Auftrag ist zur vollständigen Löschung vorgesehen."
    if cleanup_pending(job):
        return "Die Arbeitsdaten werden noch bereinigt."
    if job.data_cleaned is True and job.kind in {"BUILD", "PREVIEW", "UPDATE"}:
        return "Die Arbeitsdaten wurden bereinigt. Bitte die Demo oder Änderung neu erstellen."
    if job.kind in {"MOCK_RUN", "ADMIN_TEST", "E2E_SEQUENCE"}:
        return "Tests bitte im Test-Tab mit einem neuen Lauf starten."
    if job.kind not in kind_labels:
        return "Für diese Auftragsart ist kein sicherer Neustart vorgesehen."
    if not isinstance(job.payload, dict):
        return "Der gespeicherte Auftragskontext ist ungültig."
    if job.kind in {"BUILD", "PREVIEW", "UPDATE"}:
        key = "update_request_id" if job.kind == "UPDATE" else "build_id"
        identifier = job.payload.get(key)
        if not valid_website_payload(job.kind, job.payload):
            return "Der Website-Auftrag besitzt keinen gültigen Kontext."
        record = database.session.get(UpdateRequest if job.kind == "UPDATE" else WebsiteBuild, identifier)
        if record is None:
            return "Der zugehörige Website- oder Änderungsauftrag ist nicht mehr vorhanden."
        customer = database.session.get(Customer, record.customer_id)
        target = database.session.get(Target, customer.target_id) if customer else None
        if not target or not target.email_approved or not target.consent_at or target.telephone_status != "EMAIL_APPROVED":
            return "Für diesen Lead fehlt die aktuelle Freigabe zur Website-Bearbeitung."
        build = record if job.kind != "UPDATE" else database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == identifier))
        if job.payload.get("admin_change") and build and (build.review or {}).get("lead_git", {}).get("before"):
            return "Adminänderungen bitte über Erneut versuchen in der betreffenden Phase neu starten."
        if job.kind == "PREVIEW" and build.status != "PUSHED":
            return "Bitte zuerst die Website-Erstellung erfolgreich abschließen."
        blocked = build_retry_blocker(build) if job.kind != "PREVIEW" else None
        if blocked:
            return blocked
    if job.last_error == "MailDeliveryUncertain":
        return failure_description(job.last_error)
    if job.kind == "PUBLISH":
        if type(job.payload.get("domain_id")) is not int or type(job.payload.get("generation")) is not int:
            return "Der gespeicherte Domain-Auftragskontext ist ungültig."
        domain = database.session.get(Domain, job.payload.get("domain_id"))
        if not domain or domain.publish_generation != job.payload.get("generation") or not domain.publish_request:
            return "Dieser Domain-Auftrag wurde ersetzt oder seine Zuordnung fehlt."
    return None
