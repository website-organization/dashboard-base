from flask import Blueprint, g, jsonify

from app.access import require_role
from app.offer_settings import settings_details, update_settings
from app.offer_terms import price_fields, text_fields
from app.requests import json_body

offer_settings = Blueprint("offer_settings", __name__, url_prefix="/api/offer-settings")


@offer_settings.get("")
@require_role("ADMIN")
def read_settings():
    return jsonify(settings_details())


@offer_settings.put("")
@require_role("ADMIN")
def save_settings():
    return jsonify(update_settings(json_body({"version", *price_fields, *text_fields}), g.user.id))
