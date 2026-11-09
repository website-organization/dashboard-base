from flask import g
from sqlalchemy import select

from app.database import database
from app.lead_changes import save_lead_decision
from app.mock_run_state import owned_run_site, save_mock_step
from app.models import Customer, LeadAssignment, Target, User


def prepare_case(case):
    case, _, site, customer = owned_run_site(case.id, locked=True)
    if customer:
        save_mock_step(case, "INITIAL_BUILD")
        return
    target = database.session.scalar(select(Target).where(Target.id == site.target_id).with_for_update())
    assigned = database.session.scalar(select(LeadAssignment).where(LeadAssignment.target_id == target.id).with_for_update())
    if not assigned or assigned.freelancer_id != site.freelancer_id or target.telephone_status != "NOT_CALLED":
        raise ValueError("Mock-Target besitzt nicht seinen ursprünglichen zugeordneten Zustand")
    user = g.get("user")
    previous_case = g.get("mock_case_id")
    try:
        g.user = database.session.get(User, site.freelancer_id)
        g.mock_case_id = case.id
        save_lead_decision(target, {"status": "EMAIL_APPROVED", "consent": True})
    finally:
        g.user = user
        g.mock_case_id = previous_case
    customer = database.session.scalar(select(Customer).where(Customer.target_id == target.id))
    if customer is None or customer.slug != site.slug:
        raise ValueError("Eigene Mock-Kundenzuordnung wurde nicht erstellt")
    case.customer_id = customer.id
    case.report = {**case.report, "target_id": target.id, "freelancer_id": site.freelancer_id}
    save_mock_step(case, "INITIAL_BUILD")
