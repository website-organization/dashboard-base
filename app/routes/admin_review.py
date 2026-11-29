from urllib.parse import urlencode

from flask import Blueprint, g, redirect

from app.access import require_role
from app.admin_review_handoff import issue_admin_review_entry
from app.portal_address import customer_portal_url
from app.portal_review_access import review_customer

admin_review = Blueprint("admin_review", __name__, url_prefix="/api/admin/reviews")


@admin_review.get("/<code>/open")
@require_role("ADMIN")
def open_review(code):
    customer = review_customer(code)
    token = issue_admin_review_entry(customer, g.user)
    response = redirect(customer_portal_url(f"/portal/review/{code}/admin-entry") + "?" + urlencode({"ticket": token}), code=303)
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
