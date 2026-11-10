from flask import Blueprint, abort, jsonify, request

from app.access import require_role
from app.pagination import requested_page
from app.website_inventory import website_inventory
from app.website_publication import PublicationUnavailable
from app.website_states import publication_states, website_modes

websites = Blueprint("websites", __name__, url_prefix="/api")


@websites.get("/websites")
@require_role("ADMIN")
def list_websites():
    mode, state = request.args.get("mode"), request.args.get("publication_status")
    view = request.args.get("view")
    if view not in {None, "preview", "live"}:
        abort(400, "Ungültige Website-Ansicht")
    if mode and mode not in website_modes or state and state not in publication_states:
        abort(400, "Ungültiger Website-Statusfilter")
    search = request.args.get("search", "")
    if len(search) > 200:
        abort(400, "Suchtext ist zu lang")
    page, size = requested_page()
    slug = request.args.get("slug")
    if slug is not None and len(slug) > 80:
        abort(400, "Website-Slug ist zu lang")
    sort, direction = request.args.get("sort", "live_published_at"), request.args.get("direction", "desc")
    sorts = {"slug", "name", "mode", "publication_status", "published_at", "live_published_at", "health_status", "health_checked_at"}
    if sort not in sorts or direction not in {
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
        and (view != "preview" or record["preview_available"])
        and (view != "live" or record["production_available"])
        and (slug is None or record["slug"] == slug)
        and (not state or record["publication_status"] == state)
        and (
            not search
            or search.casefold() in " ".join(str(record[field] or "") for field in ["slug", "name", "source_url", "domain", "customer_id"]).casefold()
        )
    ]
    if view is not None:
        for record in filtered:
            record["health"] = record["preview_health"] if view == "preview" else record["production_health"]
            record["health_mode"] = "preview" if view == "preview" else "production"
            record["last_health_mode"] = record["health_mode"] if record["health"]["checked_at"] else None

    def sorting(record):
        value = record["health"]["status" if sort == "health_status" else "checked_at"] if sort.startswith("health_") else record[sort]
        return str(value or "").casefold(), record["slug"]

    filtered.sort(key=sorting, reverse=direction == "desc")
    return jsonify(items=filtered[(page - 1) * size : page * size], total=len(filtered))
