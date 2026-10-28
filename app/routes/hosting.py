from flask import Blueprint, g, jsonify
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.hosting_refresh import refresh_hosting_measurements
from app.hosting_settings import save_hosting_server, server_details
from app.models import HostingServer
from app.requests import json_body

hosting = Blueprint("hosting", __name__, url_prefix="/api/hosting-servers")
fields = {"ipv4", "disk_limit_bytes", "site_limit", "active"}


@hosting.get("")
@require_role("ADMIN")
def list_servers():
    return jsonify(items=[server_details(server) for server in database.session.scalars(select(HostingServer).order_by(HostingServer.position))])


@hosting.post("")
@require_role("ADMIN")
def create_server():
    return jsonify(save_hosting_server(json_body(fields), g.user.id)), 201


@hosting.put("/<server_id>")
@require_role("ADMIN")
def edit_server(server_id):
    return jsonify(save_hosting_server(json_body(fields | {"version"}), g.user.id, server_id))


@hosting.post("/refresh")
@require_role("ADMIN")
def refresh_servers():
    refresh_hosting_measurements()
    return list_servers()
