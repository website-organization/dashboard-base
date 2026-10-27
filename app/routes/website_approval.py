from flask import Blueprint, abort, g, jsonify, request

from app.access import require_role
from app.build_progress import BuildAlreadyRunning
from app.preview_approval import approve_preview
from app.preview_approval_state import review_context
from app.website_health import HealthAlreadyRunning
from app.website_publication import PublicationUnavailable

website_approval = Blueprint("website_approval", __name__, url_prefix="/api")


@website_approval.route("/websites/<slug>/approval", methods=["GET", "POST"])
@require_role("ADMIN")
def website_approval_status(slug):
    try:
        if request.method == "POST":
            return jsonify(approve_preview(slug, request.get_json(), g.user.id))
        state = review_context(slug)[0]
        if not state["customer_id"] and not state["commit"]:
            abort(404, "Website nicht vorhanden")
        return jsonify(state)
    except PublicationUnavailable as error:
        abort(503, str(error))
    except (BuildAlreadyRunning, HealthAlreadyRunning) as error:
        abort(409, str(error))
