import hashlib
import hmac
import re
from datetime import UTC, datetime
from urllib.parse import urlencode

from flask import abort, current_app

from app.database import database
from app.mock_run_state import owned_run_site
from app.models import MockBrowserTask
from app.preview_address import preview_url
from app.preview_approval_state import review_context
from app.preview_handoff import issue_ticket


def mock_preview_token(task, run):
    value = f"mock-preview-v1:{task.id}:{task.version}:{run.id}:{run.requested_by}".encode()
    return hmac.new(current_app.secret_key, value, hashlib.sha256).hexdigest()


def mock_preview_entry(identifier, authorization):
    if not re.fullmatch(r"[a-f0-9]{32}", identifier):
        abort(404)
    if not isinstance(authorization, str) or not re.fullmatch(r"MockReview [a-f0-9]{64}", authorization):
        abort(403, "Versionsgebundener Browser-Prüfzugang erforderlich")
    task = database.session.get(MockBrowserTask, identifier)
    if not task or task.operation not in {"preview", "review"} or task.status != "PENDING" or task.expires_at <= datetime.now(UTC):
        abort(403, "Aktiver eigener Browser-Prüfschritt erforderlich")
    case, run, _, customer = owned_run_site(task.case_id)
    expected = "MockReview " + mock_preview_token(task, run)
    if not hmac.compare_digest(authorization, expected):
        abort(403, "Versionsgebundener Browser-Prüfzugang erforderlich")
    if not customer or run.status == "RESETTING":
        abort(403)
    _, _, build, publication, _ = review_context(case.slug)
    if not build or not publication or task.version != f"{build.id}:{publication['commit']}:{publication['sequence']}":
        abort(409, "Die eigene Testvorschau wurde geändert")
    ticket = issue_ticket(customer, run.requested_by)
    return preview_url(case.slug) + "/__preview/enter?" + urlencode({"ticket": ticket})
