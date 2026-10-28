from flask import Blueprint, jsonify

from app.customer_domain import check_domain, configure_domain, domain_details
from app.requests import json_body

customer_domains = Blueprint("customer_domains", __name__, url_prefix="/api/customers")


@customer_domains.get("/<customer_id>/domain")
def details(customer_id):
    return jsonify(domain_details(customer_id))


@customer_domains.post("/<customer_id>/domain")
def configure(customer_id):
    configure_domain(customer_id, json_body({"hostname", "version", "confirmed", "confirmation_token"}))
    return jsonify(domain_details(customer_id))


@customer_domains.post("/<customer_id>/domain/check")
def check(customer_id):
    check_domain(customer_id, json_body({"version", "confirmation_token"}))
    return jsonify(domain_details(customer_id))
