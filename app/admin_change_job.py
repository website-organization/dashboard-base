from app.build_progress import BuildProgress, build_lock, check_job_lease
from app.database import database
from app.job_completed import JobCompletedWithFindings
from app.models import Customer
from app.update_queue import prepare_update, update_event, update_lock, update_request
from app.website_build import runner_options
from app.website_project_publication import publish_website_project


def execute_admin_change_job(payload):
    build_id = prepare_update(payload)
    if build_id is None:
        return
    request = update_request(payload)
    customer = database.session.get(Customer, request.customer_id)
    identifier = customer.target_id
    database.session.rollback()
    with update_lock(identifier), build_lock(build_id):
        progress = BuildProgress({"build_id": build_id})
        publish_website_project(progress, runner_options())
        request = update_request(payload)
        request.status, request.last_error = "PUSHED", None
        update_event("PUSHED")
        check_job_lease(lock=True)
        database.session.commit()
        if progress.state["pipeline"]["status"] == "COMPLETED":
            raise JobCompletedWithFindings("Adminänderungen abgeschlossen. Websitefehler stehen separat im Prüfbericht.")
