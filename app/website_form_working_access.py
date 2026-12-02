import hashlib

from flask import abort, request

from app.website_inspection_access import valid_inspection_authorization
from app.working_preview import working_candidate
from app.working_preview_session import valid_working_session


def working_form_access(customer, backend, verification):
    authorization = request.headers.get("Authorization", "")
    inspection = authorization.startswith("Inspection ") or bool(request.cookies.get("iteration_inspection"))
    working = request.cookies.get("working_preview", "")
    if not inspection and not working:
        return None
    publication = working_candidate(customer)
    if not publication or publication.get("mode") != "LIVE" or publication["build_id"] != backend.build_id:
        abort(403)
    if inspection:
        token = authorization.removeprefix("Inspection ") if authorization.startswith("Inspection ") else request.cookies["iteration_inspection"]
        allowed = request.method in {"GET", "HEAD"} or verification and request.method == "POST"
        if not allowed or not valid_inspection_authorization(customer, publication, token):
            abort(401)
        identity = "Inspection " + token
    else:
        if not valid_working_session(customer, publication, working):
            abort(401)
        identity = working
    return publication, hashlib.sha256(identity.encode()).hexdigest()
