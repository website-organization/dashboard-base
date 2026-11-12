from flask import Blueprint, abort, g, jsonify

from app.access import require_role
from app.e2e_full_report import full_report_response
from app.e2e_history import e2e_history
from app.e2e_run_details import e2e_run_details
from app.e2e_sequence_state import begin_sequence, cancel_sequence
from app.e2e_sequence_views import e2e_catalog, sequence_by_id, sequence_page, sequence_record
from app.requests import json_body

e2e_tests = Blueprint("e2e_tests", __name__, url_prefix="/api/e2e-tests")


@e2e_tests.get("/catalog")
@require_role("ADMIN")
def catalog():
    return jsonify(e2e_catalog())


@e2e_tests.get("/sequences")
@require_role("ADMIN")
def selections():
    return jsonify(sequence_page())


@e2e_tests.post("/sequences")
@require_role("ADMIN")
def start_selection():
    return jsonify(sequence_record(begin_sequence(json_body({"confirmed", "test_ids", "request_key"}), g.user.id))), 202


@e2e_tests.get("/sequences/<int:identifier>")
@require_role("ADMIN")
def selection(identifier):
    return jsonify(sequence_by_id(identifier))


@e2e_tests.post("/sequences/<int:identifier>/cancel")
@require_role("ADMIN")
def cancel_selection(identifier):
    if json_body({"confirmed"}).get("confirmed") is not True:
        abort(400, "Auswahlabbruch ausdrücklich bestätigen")
    return jsonify(sequence_record(cancel_sequence(identifier, g.user.id)))


@e2e_tests.get("")
@require_role("ADMIN")
def history():
    return jsonify(e2e_history())


@e2e_tests.get("/runs/<identifier>")
@require_role("ADMIN")
def details(identifier):
    return jsonify(e2e_run_details(identifier))


@e2e_tests.get("/runs/<identifier>/report")
@require_role("ADMIN")
def full_report(identifier):
    return full_report_response(identifier)
