from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select

from app.build_progress import build_lock
from app.database import database
from app.domain_requests import request_customer_domain
from app.interactive_access import guard_interactive_business
from app.mail_queue import queue_preview_mail
from app.models import AuditLog, Customer, Target
from app.payment_coverage import domain_payment
from app.preview_approval_state import matches_approval, review_context
from app.preview_requirements import manual_checks
from app.website_health import health_lock
from app.website_publication import published_website


def approve_preview(slug, body, actor_id, paid_customer_id=None):
    fields = {"build_id", "commit", "sequence", "confirmed", "checks"}
    if not isinstance(body, dict) or set(body) != fields or body["confirmed"] is not True:
        abort(400, "Die Kundenfreigabe muss ausdrücklich bestätigt werden.")
    if type(body["build_id"]) is not int or body["build_id"] < 1 or type(body["sequence"]) is not int:
        abort(400, "Eindeutige Build- und Veröffentlichungsversion erforderlich.")
    checks = body["checks"]
    if not isinstance(checks, dict) or set(checks) != set(manual_checks) or any(value is not True for value in checks.values()):
        abort(400, "Alle Desktop- und Mobilprüfungen müssen tatsächlich durchgeführt und bestätigt sein.")
    with build_lock(body["build_id"]), health_lock(slug):
        customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
        if customer:
            guard_interactive_business(customer)
            database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
            database.session.execute(select(Customer).where(Customer.id == customer.id).with_for_update())
        database.session.expire_all()
        state, customer, build, publication, health = review_context(slug)
        if paid_customer_id is not None and (
            not customer or customer.access_code != paid_customer_id or not domain_payment(customer) or not state["can_approve"]
        ):
            abort(409, "Nur ein bezahlt wartender Kunde mit aktuell prüfbarer Website kann hier freigegeben werden.")
        if any(body[field] != state[field] for field in ["build_id", "commit", "sequence"]):
            abort(409, "Der Website-Stand wurde geändert; bitte die aktuelle Version erneut prüfen.")
        if state["reason"]:
            abort(409, state["reason"])
        if published_website(slug) != publication:
            abort(409, "Die Veröffentlichung wurde während der Freigabe geändert.")
        review = dict(build.review or {})
        if not matches_approval(build, publication):
            review["manual_approval"] = {
                "build_id": build.id,
                "commit": publication["commit"],
                "sequence": publication["sequence"],
                "approved_at": datetime.now(UTC).isoformat(),
                "approved_by": actor_id,
                "health_checked_at": health["checked_at"],
                "checks": checks,
            }
            database.session.add(AuditLog(actor_id=actor_id, action="APPROVE_PREVIEW", entity=f"preview:{build.id}:{publication['commit']}"))
        review["preview"] = {**review.get("preview", {}), "status": "APPROVED", "manual_review": "PASSED"}
        build.review = review
        customer.preview_status = "READY"
        queue_preview_mail(customer)
        request_customer_domain(customer)
        database.session.commit()
        return review_context(slug)[0]
