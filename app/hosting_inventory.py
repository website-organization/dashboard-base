from app.database import database
from app.hosting_capacity import production_server
from app.models import HostingServer


def hosting_inventory_fields(customer):
    server = database.session.get(HostingServer, customer.hosting_server_id) if customer and customer.hosting_server_id else None
    if not production_server(server):
        server = None
    return {
        "hosting_server_id": server.id if server else None,
        "hosting_ipv4": server.ipv4 if server else None,
        "preview_hosting_ipv4": "31.70.152.194",
    }
