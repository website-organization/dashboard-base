from flask import Blueprint, g, jsonify

from app.access import require_role
from app.billing_settings import billing_settings_details, update_billing_settings
from app.billing_settings_validation import billing_limits
from app.requests import json_body

billing_settings = Blueprint("billing_settings", __name__, url_prefix="/api/billing-settings")


@billing_settings.get("")
@require_role("ADMIN")
def read_billing_settings():
    return jsonify(billing_settings_details())


@billing_settings.put("")
@require_role("ADMIN")
def save_billing_settings():
    return jsonify(update_billing_settings(json_body({"version", "tax_included", *billing_limits}), g.user.id))
