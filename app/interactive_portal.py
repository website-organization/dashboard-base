from sqlalchemy import select

from app.database import database
from app.interactive_browser import finish_requested_browser
from app.interactive_definition import interactive_control
from app.interactive_state import interactive_permission, interactive_transition, save_interactive_control
from app.mock_browser import run_browser_step
from app.mock_run_business import configure_case_domain, inspect_case_invoice, order_case, pay_case
from app.mock_run_checks import live_version, publication_version, waiting
from app.mock_run_preview import accept_case_version, wait_initial_mail
from app.mock_run_state import owned_run_site
from app.models import CustomerOrder, Domain, PortalAcceptance, PortalRequest, UpdateRequest, WebsiteBuild
from app.portal_acceptance_state import valid_acceptance


def accept_interactive_version(case, updated=False):
    selected = case.report["updated" if updated else "initial"]
    acceptance = database.session.scalar(
        select(PortalAcceptance).where(PortalAcceptance.customer_id == case.customer_id, PortalAcceptance.build_id == selected["build_id"])
    )
    if valid_acceptance(acceptance) and acceptance.publication == selected["publication"]:
        finish_requested_browser(case, "accept", selected)
        interactive_transition(case, "UPDATED_LIVE" if updated else "ORDER")
    elif interactive_permission(case):
        accept_case_version(case, updated)


def order_interactive_case(case):
    order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == case.customer_id))
    if order is not None:
        finish_requested_browser(case, "order", case.report["initial"])
        interactive_transition(case, "INVOICE", order_id=order.id)
    elif interactive_permission(case):
        order_case(case)


def pay_interactive_case(case):
    if interactive_permission(case):
        pay_case(case)


def configure_interactive_domain(case):
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == case.customer_id))
    if domain and domain.hostname == "live-" + case.slug + ".bievjucs-websites.de" and domain.dns_ready:
        finish_requested_browser(case, "domain", case.report["initial"])
        interactive_transition(case, "LIVE", domain_id=domain.id, dns_checked_at=domain.dns_checked_at.isoformat())
    elif interactive_permission(case):
        configure_case_domain(case)


def inspect_interactive_live(case, updated=False):
    case, run, _, _ = owned_run_site(case.id)
    selected = case.report["updated" if updated else "initial"]
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == case.customer_id))
    waiting(
        live_version(case, selected["publication"]), "PUBLISH", {"domain_id": domain.id, "generation": domain.publish_generation} if domain else {}
    )
    proof = run_browser_step(case.id, "live", publication_version(selected["build_id"], selected["publication"]))
    completed = list(case.report.get("completed_update_builds", []))
    if updated and selected["build_id"] not in completed:
        completed.append(selected["build_id"])
    save_interactive_control(run, updates=len(completed))
    build = database.session.get(WebsiteBuild, selected["build_id"])
    baseline = max(case.report.get("update_baseline_id", 0), build.update_request_id or 0)
    interactive_transition(
        case,
        "UPDATE",
        completed_update_builds=completed,
        update_baseline_id=baseline,
        **{"updated_live_task_id" if updated else "initial_live_task_id": proof["id"]},
    )


def request_interactive_update(case):
    case, run, _, _ = owned_run_site(case.id)
    control = interactive_control(run.report)
    if control["mode"] == "AUTOMATIC" and control["updates"] >= 3:
        interactive_transition(case, "COMPLETE", complete=True)
        return
    selected = case.report["updated" if control["updates"] else "initial"]
    query = (
        select(UpdateRequest)
        .join(PortalRequest)
        .where(UpdateRequest.customer_id == case.customer_id, UpdateRequest.id > case.report.get("update_baseline_id", 0))
        .order_by(UpdateRequest.id)
    )
    requests = list(database.session.scalars(query))
    if not requests and interactive_permission(case):
        run_browser_step(case.id, "update", publication_version(selected["build_id"], selected["publication"]))
        requests = list(database.session.scalars(query))
    if len(requests) > 1:
        raise ValueError("Mehrere neue interaktive Promptaufträge müssen getrennt geprüft werden")
    if requests:
        finish_requested_browser(case, "update", selected)
        interactive_transition(case, "UPDATED_BUILD", update_request_id=requests[0].id)


portal_steps = {
    "INITIAL_MAIL": wait_initial_mail,
    "INITIAL_ACCEPT": accept_interactive_version,
    "ORDER": order_interactive_case,
    "INVOICE": inspect_case_invoice,
    "PAYMENT": pay_interactive_case,
    "DOMAIN": configure_interactive_domain,
    "LIVE": inspect_interactive_live,
    "UPDATE": request_interactive_update,
    "UPDATED_ACCEPT": lambda case: accept_interactive_version(case, updated=True),
    "UPDATED_LIVE": lambda case: inspect_interactive_live(case, updated=True),
}
