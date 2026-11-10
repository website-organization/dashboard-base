from flask import Blueprint, g, jsonify

from app.access import require_role
from app.admin_preview_settings import generate_preview_password, preview_settings_details
from app.requests import json_body

admin_preview = Blueprint("admin_preview", __name__, url_prefix="/api/admin/preview-password")


@admin_preview.get("")
@require_role("ADMIN")
def settings():
    return jsonify(preview_settings_details())


@admin_preview.post("")
@require_role("ADMIN")
def generate():
    return jsonify(generate_preview_password(json_body({"version", "confirmed"}), g.user.id))
