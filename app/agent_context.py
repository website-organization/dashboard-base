import ipaddress
from contextlib import suppress
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.agent_files import website_slug
from app.database import database
from app.demo_access import customer_demo_expired
from app.models import Customer, Target, WebsiteBuild


class AgentRequestError(ValueError):
    pass


def build_context(payload):
    if not isinstance(payload, dict) or set(payload) != {"build_id"} or type(payload["build_id"]) is not int or payload["build_id"] < 1:
        raise AgentRequestError("Eindeutiger Website-Build erforderlich")
    record = database.session.execute(
        select(WebsiteBuild, Customer, Target)
        .options(defer(WebsiteBuild.review_summary))
        .join(Customer, WebsiteBuild.customer_id == Customer.id)
        .join(Target, Customer.target_id == Target.id)
        .where(WebsiteBuild.id == payload["build_id"])
    ).one_or_none()
    if record is None:
        raise AgentRequestError("Website-Build nicht vorhanden")
    build, customer, target = record
    if customer_demo_expired(customer):
        raise AgentRequestError("Die unbezahlte Demo ist abgelaufen; keine weitere Website-Erstellung oder Änderung erlaubt")
    if build.update_request_id is not None:
        from app.update_context import update_brief

        return build.id, update_brief(build, customer)
    if not target.email_approved or not target.consent_at or target.telephone_status != "EMAIL_APPROVED":
        raise AgentRequestError("Website-Erstellung wurde nicht freigegeben")
    source = target.url.strip()
    try:
        parsed = urlsplit(source)
        valid = (
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and parsed.username is None
            and parsed.password is None
            and parsed.port in {None, 80, 443}
        )
        host = (parsed.hostname or "").lower().rstrip(".")
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            valid = False
        with suppress(ValueError):
            valid = valid and ipaddress.ip_address(host).is_global
        source.encode("utf-8")
        valid = valid and len(source) <= 4096 and not any(ord(character) < 32 or ord(character) == 127 for character in source)
    except ValueError:
        valid = False
    if not valid:
        raise AgentRequestError("Öffentliche Website-URL ohne Anmeldeinformationen erforderlich")
    slug = website_slug(customer.slug)
    return build.id, {"slug": slug, "source_url": source, "allowed_directory": f"all_websites/{slug}/"}
