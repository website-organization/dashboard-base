from flask import Blueprint, jsonify

from app.customer_offer import customer_details
from app.customer_orders import confirm_order
from app.requests import json_body

customers = Blueprint("customers", __name__, url_prefix="/api/customers")


@customers.get("/<customer_id>")
def details(customer_id):
    return jsonify(customer_details(customer_id))


@customers.post("/<customer_id>/orders")
def order(customer_id):
    confirm_order(customer_id, json_body({"confirmation_token", "confirmed", "billing"}))
    return jsonify(customer_details(customer_id))
