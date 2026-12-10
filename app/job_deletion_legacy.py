from sqlalchemy import select

from app.database import database
from app.job_report_legacy import build_job_ids
from app.models import Customer, Job, WebsiteBuild


def cleaned_initial_generation(build, lead):
    if build.update_request_id or build.commit_sha or (lead / "initiale_vorschau_erstellung").exists():
        return False
    allowed = {"AGENTS.md", ".lead-directories.json", "regeln"}
    if lead.exists() and any(path.name not in allowed or path.is_symlink() for path in lead.iterdir()):
        return False
    customer = database.session.get(Customer, build.customer_id)
    if customer is None:
        return False
    other = database.session.scalar(
        select(WebsiteBuild.id)
        .join(Customer, Customer.id == WebsiteBuild.customer_id)
        .where(Customer.target_id == customer.target_id, WebsiteBuild.id != build.id)
        .limit(1)
    )
    jobs = list(database.session.scalars(select(Job).where(Job.id.in_(build_job_ids(build)))))
    return other is None and bool(jobs) and all(job.data_cleaned is True and job.status == "CANCELLED" for job in jobs)
