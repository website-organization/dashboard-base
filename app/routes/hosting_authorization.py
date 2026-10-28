from flask import Blueprint, Response, request

from app.hosting_permit import hosting_permit_authorized

hosting_authorization = Blueprint("hosting_authorization", __name__, url_prefix="/api/hosting-reservations")


@hosting_authorization.get("/<int:reservation_id>/authorize")
def authorize(reservation_id):
    allowed = hosting_permit_authorized(reservation_id, request.args.get("proof", ""), request.args.get("record_sha256", ""))
    return Response(status=204 if allowed else 403)
