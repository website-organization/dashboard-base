from flask import g

from app.agent_context import build_context
from app.database import database
from app.job_completed import JobCompletedWithFindings
from app.models import WebsiteBuild


def current_build_job(build_id):
    envelope = g.get("job_envelope")
    if envelope and envelope["kind"] in {"BUILD", "PREVIEW"} and envelope["payload"] == {"build_id": build_id}:
        return envelope["id"]
    return None


def run_website_job(payload):
    from app.website_build import create_website
    from app.website_preview import check_preview

    build_id, _ = build_context(payload)
    build = database.session.get(WebsiteBuild, build_id)
    if build.status != "PUSHED" or not build.commit_sha:
        create_website(payload)
    database.session.expire_all()
    build = database.session.get(WebsiteBuild, build_id)
    if build.status == "PUSHED" and build.commit_sha:
        check_preview(payload)
    if (build.review_summary or {}).get("job_view", {}).get("pipeline", {}).get("status") == "COMPLETED":
        raise JobCompletedWithFindings("Die Vorschau ist zur Adminfreigabe bereit. Websitebefunde stehen im Prüfbericht.")
