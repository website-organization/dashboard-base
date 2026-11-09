from flask import request

from app.portal_access import portal_customer, verify_portal_csrf
from app.portal_questions import reply_identifier
from app.portal_updates import submit_portal_update
from app.portal_uploads import uploaded_files


def submit_from_form():
    customer = portal_customer()
    verify_portal_csrf()
    uploads = uploaded_files(request.files.getlist("attachments"))
    reply_to = reply_identifier(request.form.get("reply_to"))
    return submit_portal_update(customer, request.form.get("prompt"), request.form.get("request_key"), uploads, reply_to)
