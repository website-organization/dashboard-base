from urllib.parse import urlencode

from flask import Blueprint, abort, g, redirect, request

from app.access import require_role
from app.admin_review_handoff import issue_admin_review_entry
from app.portal_address import customer_portal_url
from app.portal_review_access import review_customer
from app.preview_address import preview_url
from app.preview_handoff import issue_ticket

admin_review = Blueprint("admin_review", __name__, url_prefix="/api/admin/reviews")


@admin_review.get("/<code>/open")
@require_role("ADMIN")
def open_review(code):
    customer = review_customer(code)
    destination = request.args.get("destination", "review")
    mobile = request.args.get("mobile") == "1"
    if destination == "preview" and not mobile:
        token = issue_ticket(customer, g.user.id)
        location = preview_url(customer.slug) + "/__preview/enter"
    elif destination in {"preview", "review", "original"}:
        token = issue_admin_review_entry(customer, g.user)
        location = customer_portal_url(f"/portal/review/{code}/admin-entry")
    else:
        abort(400, "Ungültiges Vorschauziel")
    parameters = {"ticket": token}
    if destination == "original" or (destination == "preview" and mobile):
        parameters["mobile"] = "original" if destination == "original" else "published"
    response = redirect(location + "?" + urlencode(parameters), code=303)
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
