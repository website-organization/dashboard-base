from datetime import UTC, datetime

from flask import abort, current_app, request
from itsdangerous import URLSafeSerializer

from app.database import database
from app.models import WebsiteBuild
from app.source_function_access import function_access_serializer
from app.source_function_inventory import inventory_digest
from app.website_form_access import form_access, form_rate
from app.website_form_challenge import read_challenge
from app.website_form_fields import form_fields
from app.website_form_input import supplied_form_fields
from app.website_form_response import form_response, requested_language
from app.website_inspection_access import inspection_access_serializer


def form_verification_serializer():
    return URLSafeSerializer(current_app.secret_key, salt="source-function-form-verification-v1")


def verify_form_submission(identifier, key):
    authorization = request.headers.get("Authorization", "")
    inspection = authorization.startswith("Inspection ")
    if not authorization.startswith("Functions ") and not inspection:
        abort(401)
    backend, _, publication, identity = form_access(identifier, key, verification=True)
    form_rate(identifier, identity, "verification", 12)
    supplied = supplied_form_fields()
    challenge = read_challenge(backend, key, publication, identity, supplied)
    fields = form_fields(backend.contracts[key]["form"], supplied)
    if inspection:
        task = inspection_access_serializer().loads(authorization.removeprefix("Inspection "))
        build = database.session.get(WebsiteBuild, task["build_id"])
        task["payload_sha256"] = build.review["iteration_browser"]["current"]["payload_sha256"]
        publication_identity = {name: publication[name] for name in ("build_id", "round", "mode")}
    else:
        task = function_access_serializer().loads(authorization.removeprefix("Functions "))
        publication_identity = {name: publication[name] for name in ("commit", "sequence", "source_tree")}
    proof = {
        "version": 1,
        "build_id": identifier,
        "key": key,
        "backend_version": backend.version,
        "source_sha256": backend.source_sha256,
        "task_id": task["task_id"],
        "payload_sha256": task["payload_sha256"],
        "publication": publication_identity,
        "nonce": challenge["nonce"],
        "fields_sha256": inventory_digest(fields),
        "checked_at": datetime.now(UTC).isoformat(),
    }
    response = form_response(requested_language())
    response.headers["X-Website-Form-Verification"] = form_verification_serializer().dumps(proof)
    return response
