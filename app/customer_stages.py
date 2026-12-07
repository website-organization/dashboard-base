from sqlalchemy import and_, case, or_, select

from app.demo_work import demo_jobs
from app.models import Customer, CustomerOrder, Domain, Invoice, MailDelivery, WebsiteBuild
from app.preview_requirements import build_checks

customer_categories = (
    "DEMO_NOT_STARTED",
    "DEMO_PREPARING",
    "DEMO_UPDATING",
    "DEMO_REVIEW",
    "MAIL_SENT",
    "INVOICE_REQUESTED",
    "PAID_DNS_PENDING",
    "LIVE_PREPARING",
    "LIVE",
)


def customer_stage(paid):
    runtime_links = WebsiteBuild.review["checks"]["original_runtime_links"].astext
    update_checks = build_checks - {"original_text", "original_links", "original_forms"} | {"update_scope", "local_links", "existing_forms"}
    checked = or_(
        and_(
            WebsiteBuild.review["independent_website"].as_boolean().is_(True),
            WebsiteBuild.review["checks"]["selective_build"].astext == "PASSED",
            or_(
                WebsiteBuild.review["checks"]["iteration_inspection"].astext == "PASSED",
                WebsiteBuild.review["job_view"]["pipeline"]["status"].astext == "COMPLETED",
            ),
        ),
        and_(WebsiteBuild.update_request_id.is_(None), *(WebsiteBuild.review["checks"][name].astext == "PASSED" for name in build_checks)),
        and_(WebsiteBuild.update_request_id.is_not(None), *(WebsiteBuild.review["checks"][name].astext == "PASSED" for name in update_checks)),
    )
    functions = or_(
        and_(
            WebsiteBuild.review["independent_website"].as_boolean().is_(True),
            WebsiteBuild.review["source_functions_verified"].as_boolean().is_(True),
        ),
        WebsiteBuild.review["source_function_policy"].astext.is_(None),
        and_(
            WebsiteBuild.review["source_function_policy"].astext == "1",
            WebsiteBuild.review["source_functions"]["status"].astext == "PASSED",
            WebsiteBuild.review["source_functions_verified"].as_boolean().is_(True),
        ),
    )
    sent = (
        select(MailDelivery.id)
        .where(MailDelivery.customer_id == Customer.id, MailDelivery.template == "PREVIEW", MailDelivery.status == "SENT")
        .exists()
    )
    unfinished_initial = and_(WebsiteBuild.update_request_id.is_(None), WebsiteBuild.status.not_in(["PUSHED", "UNCHANGED"]))
    return case(
        (and_(paid, Customer.live.is_(True), Domain.dns_ready.is_(True), Domain.tls_ready.is_(True), Domain.publish_state == "LIVE"), "LIVE"),
        (and_(paid, Domain.dns_ready.is_(True)), "LIVE_PREPARING"),
        (paid, "PAID_DNS_PENDING"),
        (CustomerOrder.id.is_not(None) | Invoice.id.is_not(None), "INVOICE_REQUESTED"),
        (sent, "MAIL_SENT"),
        (demo_jobs(Customer.id, True).correlate(Customer).exists(), "DEMO_UPDATING"),
        (demo_jobs(Customer.id, False).correlate(Customer).exists(), "DEMO_PREPARING"),
        (or_(unfinished_initial, WebsiteBuild.id.is_(None)), "DEMO_NOT_STARTED"),
        (
            and_(
                checked,
                functions,
                or_(runtime_links.is_(None), runtime_links.in_(["NOT_REQUIRED", "PASSED"])),
                WebsiteBuild.status == "PUSHED",
                WebsiteBuild.commit_sha.is_not(None),
                Customer.preview_status.in_(["REVIEW_PENDING", "READY"]),
            ),
            "DEMO_REVIEW",
        ),
        else_="DEMO_PREPARING",
    ).label("category")
