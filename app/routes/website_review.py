from flask import Blueprint, abort, g, jsonify

from app.access import require_role
from app.database import database
from app.models import AuditLog
from app.preview_review import review_credentials
from app.website_publication import PublicationUnavailable, published_website

website_review = Blueprint("website_review", __name__, url_prefix="/api")


@website_review.post("/websites/<slug>/review-access")
@require_role("ADMIN")
def grant_website_review(slug):
    try:
        publication = published_website(slug)
    except PublicationUnavailable as error:
        abort(503, str(error))
    if not publication:
        abort(404, "Website ist nicht veröffentlicht")
    credentials = review_credentials(publication)
    database.session.add(AuditLog(actor_id=g.user.id, action="GRANT_WEBSITE_REVIEW", entity=slug))
    database.session.commit()
    return jsonify(credentials)
