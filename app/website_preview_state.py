from flask import g

from app.acceptance_gate import acceptance_gate_error
from app.build_progress import check_job_lease
from app.database import database
from app.models import JobLog
from app.preview_approval_state import matches_approval
from app.source_function_review import source_function_review_error
from app.website_publication import PublicationUnavailable, published_website


def preview_state(build, customer, values):
    check_job_lease(lock=True)
    review = dict(build.review or {})
    function_error = None
    publication = None
    try:
        publication = published_website(customer.slug)
        function_error = source_function_review_error(build, publication)
        approved = values.get("health_status") == "PASSED" and function_error is None and matches_approval(build, publication)
    except PublicationUnavailable:
        approved = False
        function_error = source_function_review_error(build, None)
    if approved:
        values = {**values, "status": "APPROVED", "manual_review": "PASSED"}
    elif function_error and values.get("health_status") == "PASSED":
        values = {**values, "status": "FUNCTIONS_PENDING", "manual_review": "PENDING", "function_error": function_error}
    review["preview"] = {**review.get("preview", {}), **values}
    if function_error is None:
        review["preview"].pop("function_error", None)
    build.review = review
    eligible = values.get("health_status") == "PASSED" and function_error is None and acceptance_gate_error(build, publication) is None
    customer.preview_status = "READY" if approved else "REVIEW_PENDING" if eligible else "PENDING"
    envelope = g.get("job_envelope")
    if envelope:
        database.session.add(JobLog(job_id=envelope["id"], event="PREVIEW:" + values["status"]))
    database.session.commit()
