from flask import Blueprint, request

from app.customer_form_smtp import send_customer_form
from app.customer_form_submission import parse_customer_form
from app.website_form_access import form_rate

customer_forms = Blueprint("customer_forms", __name__)


@customer_forms.after_request
def allow_public_form(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@customer_forms.post("/api/website/contact")
def submit():
    request.max_content_length = 65536
    recipient, reply_to, body = parse_customer_form(request.get_json(), request.args.get("key", ""))
    form_rate(recipient, request.remote_addr or "", "customer-contact", 5)
    send_customer_form(recipient, reply_to, body)
    return "", 204
