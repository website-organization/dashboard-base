from sqlalchemy import select

from app.database import database
from app.models import WebsiteBuild


def phase_retry_allowed(build, review):
    if build is None or not review.get("independent_website") or review.get("phase_retry_cleanup"):
        return False
    if review.get("pipeline", {}).get("policy") in {7, 8}:
        newer = database.session.scalar(
            select(WebsiteBuild.id).where(WebsiteBuild.customer_id == build.customer_id, WebsiteBuild.id > build.id).limit(1)
        )
        if newer is not None:
            return False
    unpublished = not build.commit_sha and build.status != "PUSHED"
    status = review.get("pipeline", {}).get("status")
    terminal = {"COMPLETED", "PASSED"} if review.get("pipeline", {}).get("policy") in {7, 8} else {"COMPLETED"}
    unapproved_findings = status in terminal and not review.get("manual_approval", {}).get("approved_at")
    return unpublished or unapproved_findings
