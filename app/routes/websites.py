from flask import Blueprint, abort, jsonify, request

from app.access import require_role
from app.website_inventory import website_inventory
from app.website_publication import PublicationUnavailable
from app.website_states import publication_states, website_modes

websites = Blueprint("websites", __name__, url_prefix="/api")


@websites.get("/websites")
@require_role("ADMIN")
def list_websites():
    mode, state = request.args.get("mode"), request.args.get("publication_status")
    if mode and mode not in website_modes or state and state not in publication_states:
        abort(400, "Ungültiger Website-Statusfilter")
    search = request.args.get("search", "")
    if len(search) > 200:
        abort(400, "Suchtext ist zu lang")
    try:
        page, size = int(request.args.get("page", 1)), int(request.args.get("page_size", 25))
    except ValueError:
        abort(400, "Ungültige Website-Seite")
    if page < 1 or not 1 <= size <= 100:
        abort(400, "Ungültige Website-Seitengröße")
    sort, direction = request.args.get("sort", "published_at"), request.args.get("direction", "desc")
    if sort not in {"slug", "name", "mode", "publication_status", "published_at", "health_status", "health_checked_at"} or direction not in {
        "asc",
        "desc",
    }:
        abort(400, "Ungültige Website-Sortierung")
    try:
        records = website_inventory()
    except PublicationUnavailable as error:
        abort(503, str(error))
    filtered = [
        record
        for record in records
        if (not mode or record["mode"] == mode)
        and (not state or record["publication_status"] == state)
        and (not search or search.casefold() in " ".join(str(record[field] or "") for field in ["slug", "name", "domain", "customer_id"]).casefold())
    ]

    def sorting(record):
        value = record["health"]["status" if sort == "health_status" else "checked_at"] if sort.startswith("health_") else record[sort]
        return str(value or "").casefold(), record["slug"]

    filtered.sort(key=sorting, reverse=direction == "desc")
    return jsonify(items=filtered[(page - 1) * size : page * size], total=len(filtered))
