from flask import g
from sqlalchemy import select

from app.database import database
from app.interactive_definition import interactive_branches, interactive_control
from app.interactive_state import interactive_permission, interactive_transition, locked_interactive_run, save_interactive_control
from app.lead_changes import save_lead_decision
from app.mock_run_state import owned_run_site
from app.models import Customer, Target, User


def assign_interactive_lead(case):
    _, _, site, customer = owned_run_site(case.id)
    target = database.session.get(Target, site.target_id)
    if customer or target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at:
        raise ValueError("Interaktiver Test benötigt seinen vollständig zurückgesetzten eigenen Lead")
    interactive_transition(case, "LEAD", target_id=target.id, freelancer_id=site.freelancer_id)


def observe_interactive_lead(case):
    case, run, site, _ = owned_run_site(case.id)
    target = database.session.get(Target, site.target_id)
    if target.telephone_status == "NOT_CALLED" and interactive_permission(case):
        database.session.commit()
        user = database.session.scalar(select(User).where(User.id == site.freelancer_id).with_for_update())
        target = database.session.scalar(
            select(Target).where(Target.id == site.target_id).with_for_update().execution_options(populate_existing=True)
        )
        run = locked_interactive_run(run.id)
        control = interactive_control(run.report)
        if control["status"] != "RUNNING" or target.telephone_status != "NOT_CALLED":
            database.session.rollback()
            return
        branch = interactive_branches[control["branch_index"]] if control["mode"] == "AUTOMATIC" else "EMAIL_APPROVED"
        status = branch if branch in {"NOT_SUITABLE", "REJECTED"} else "EMAIL_APPROVED"
        previous_user, previous = g.get("user"), g.get("mock_case_id")
        try:
            g.user, g.mock_case_id = user, case.id
            save_lead_decision(target, {"status": status, "consent": status == "EMAIL_APPROVED"})
            database.session.commit()
        finally:
            g.user, g.mock_case_id = previous_user, previous
    if target.telephone_status in {"NOT_SUITABLE", "REJECTED"}:
        case.report = {**case.report, "lead_result": target.telephone_status, "complete": True}
        save_interactive_control(run, status="REJECTED", continue_revision=None)
        database.session.commit()
    elif target.telephone_status == "EMAIL_APPROVED":
        customer = database.session.scalar(select(Customer).where(Customer.target_id == target.id))
        if not customer or customer.slug != site.slug or not target.email_approved or not target.consent_at:
            raise ValueError("Die gespeicherte Zustimmung besitzt noch keine eindeutige eigene Kundenzuordnung")
        case.customer_id = customer.id
        interactive_transition(case, "INITIAL_BUILD", lead_result="EMAIL_APPROVED")
