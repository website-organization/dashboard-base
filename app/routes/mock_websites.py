from flask import Blueprint, g, jsonify

from app.access import require_role
from app.mock_setup import ensure_mock_sites, mock_catalog
from app.requests import json_body

mock_websites = Blueprint("mock_websites", __name__, url_prefix="/api/mock-websites")


@mock_websites.get("")
@require_role("ADMIN")
def catalog():
    return jsonify(mock_catalog())


@mock_websites.post("/setup")
@require_role("ADMIN")
def setup():
    json_body(set())
    return jsonify(ensure_mock_sites(g.user.id))
