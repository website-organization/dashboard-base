from urllib.parse import urlencode, urlsplit

from flask import abort

from app.database import database
from app.models import Target
from app.preview_address import preview_url
from app.preview_handoff import issue_ticket
from app.working_preview_ticket import issue_working_ticket


def original_website_url(target):
    source = (target.url or "").strip()
    try:
        address = urlsplit(source)
        if address.scheme in {"http", "https"} and address.hostname and address.username is None:
            return source
    except ValueError:
        pass
    return None


def website_destination(customer, kind, reviewer_id=None, reviewer_version=None):
    if kind == "original":
        source = original_website_url(database.session.get(Target, customer.target_id))
        if not source:
            abort(404, "Für diese Website ist keine Originaladresse hinterlegt.")
        return source
    if kind == "working":
        if reviewer_id is None:
            abort(403)
        parameters = {"ticket": issue_working_ticket(customer, reviewer_id, reviewer_version), "working": "1"}
    elif kind == "published":
        parameters = {"ticket": issue_ticket(customer, reviewer_id, reviewer_version)}
    else:
        abort(404)
    return preview_url(customer.slug) + "/__preview/enter?" + urlencode(parameters)
