from flask import session
from werkzeug.exceptions import HTTPException

from app.customer_access import customer_access_allowed
from app.database import database
from app.demo_access import preview_identity
from app.models import Customer, User
from app.portal_access import portal_customer
from app.portal_review_access import reviewer


def remember_live_customer(customer):
    current = session.get("live_customers")
    records = dict(current) if isinstance(current, dict) else {}
    records.pop(customer.id, None)
    records[customer.id] = preview_identity(customer)
    session["live_customers"] = dict(list(records.items())[-8:])


def live_identity(application, headers, customer_id=None):
    with application.app_context(), application.test_request_context("/api/live", headers=headers):
        if customer_id is not None:
            customer = database.session.get(Customer, customer_id)
            records = session.get("live_customers")
            expected = records.get(customer_id) if isinstance(records, dict) else None
            if customer and expected == preview_identity(customer) and customer_access_allowed(customer):
                return "customer:" + customer.id
            return None
        if session.get("user_id"):
            user = database.session.get(User, session["user_id"])
            if user and user.role in {"ADMIN", "FREELANCER"}:
                return "admin" if user.role == "ADMIN" else "freelancer:" + str(user.id)
            return None
        if reviewer() is not None:
            return "admin"
        try:
            return "customer:" + portal_customer().id
        except HTTPException:
            return None
