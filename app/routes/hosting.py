from flask import Blueprint, g, jsonify
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.hosting_capacity import capacity_details, production_server
from app.hosting_overview import hosting_overview
from app.hosting_refresh import refresh_hosting_measurements
from app.hosting_server_record import server_details
from app.hosting_settings import save_hosting_server
from app.models import HostingServer
from app.requests import json_body

hosting = Blueprint("hosting", __name__, url_prefix="/api/hosting-servers")
fields = {"ipv4", "active", "bandwidth_ceiling_bps", "bandwidth_source"}


@hosting.get("")
@require_role("ADMIN")
def list_servers():
    servers = list(database.session.scalars(select(HostingServer).order_by(HostingServer.position)))
    details = {server.id: capacity_details(server) for server in servers if production_server(server)}
    preview = next((server for server in servers if server.role == "PREVIEW"), None)
    return jsonify(
        items=[server_details(server, details[server.id]) for server in servers if production_server(server)],
        preview=server_details(preview) if preview else None,
        overview=hosting_overview(servers, details),
    )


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
