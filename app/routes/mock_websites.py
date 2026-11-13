import base64
import re
from io import BytesIO

from flask import Blueprint, abort, g, jsonify, request, send_file

from app.access import require_role
from app.database import database
from app.interactive_definition import interactive_control
from app.mock_preview_entry import mock_preview_entry
from app.mock_run_reset import begin_reset
from app.mock_run_state import begin_mock_run
from app.mock_run_views import browser_ready, run_record, run_status
from app.mock_setup import ensure_mock_sites, mock_catalog
from app.models import MockBrowserTask, MockRun
from app.requests import json_body

mock_websites = Blueprint("mock_websites", __name__, url_prefix="/api/mock-websites")


@mock_websites.post("/browser-tasks/<task_id>/preview-entry")
def preview_entry(task_id):
    json_body(set())
    return jsonify(url=mock_preview_entry(task_id, request.headers.get("Authorization")))


@mock_websites.get("")
@require_role("ADMIN")
def catalog():
    return jsonify(mock_catalog())


@mock_websites.post("/setup")
@require_role("ADMIN")
def setup():
    json_body(set())
    return jsonify(ensure_mock_sites(g.user.id))


@mock_websites.get("/runs")
@require_role("ADMIN")
def status():
    return jsonify(run_status())


@mock_websites.post("/runs")
@require_role("ADMIN")
def start():
    body = json_body({"request_key", "confirmed"})
    if body.get("confirmed") is not True:
        abort(400, "Gesamttest ausdrücklich starten")
    if not browser_ready():
        abort(503, "Der Browser-Prüfer ist noch nicht bereit.")
    return jsonify(run_record(begin_mock_run(g.user.id, body.get("request_key")))), 202


@mock_websites.post("/runs/<run_id>/cancel")
@require_role("ADMIN")
def cancel(run_id):
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        abort(404)
    body = json_body({"confirmed"})
    if body.get("confirmed") is not True:
        abort(400, "Testende und Zurücksetzen ausdrücklich bestätigen")
    run = database.session.get(MockRun, run_id)
    if run is None:
        abort(404)
    if interactive_control(run.report):
        abort(409, "Interaktive Tests bitte im eigenen Testtab beenden oder ausdrücklich bereinigen.")
    begin_reset(run_id, "ADMIN_CANCELLED")
    return jsonify(run_record(run))


@mock_websites.get("/browser-tasks/<task_id>/images/<int:index>")
@require_role("ADMIN")
def screenshot(task_id, index):
    if not re.fullmatch(r"[a-f0-9]{32}", task_id) or not 0 <= index < 4:
        abort(404)
    task = database.session.get(MockBrowserTask, task_id)
    images = (task.proof or {}).get("images", []) if task else []
    if index >= len(images):
        abort(404)
    return send_file(BytesIO(base64.b64decode(images[index]["content"], validate=True)), mimetype="image/jpeg", etag=False)
