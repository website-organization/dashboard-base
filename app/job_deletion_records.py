from sqlalchemy import delete, select

from app.database import database
from app.models import (
    Job,
    JobAttempt,
    JobLog,
    JobReport,
    PortalAcceptance,
    PreviewTicket,
    UpdateRequest,
    WebsiteAsset,
    WebsiteBuild,
    WebsiteFormBackend,
    WebsiteFormMessage,
    WebsiteHealth,
    WebsiteImageQuality,
    WebsitePresentationView,
)


def delete_generation_records(build, identifiers, customer, remaining):
    for model, condition in (
        (JobLog, JobLog.job_id.in_(identifiers)),
        (JobAttempt, JobAttempt.job_id.in_(identifiers)),
        (WebsiteFormMessage, WebsiteFormMessage.backend_id == build.id),
        (WebsiteFormBackend, WebsiteFormBackend.build_id == build.id),
        (PortalAcceptance, PortalAcceptance.build_id == build.id),
        (WebsiteAsset, WebsiteAsset.build_id == build.id),
        (WebsitePresentationView, WebsitePresentationView.build_id == build.id),
        (JobReport, JobReport.build_id == build.id),
        (PreviewTicket, (PreviewTicket.customer_id == customer.id) & (PreviewTicket.publication["build_id"].astext == str(build.id))),
    ):
        database.session.execute(delete(model).where(condition))
    if build.commit_sha and not any(other.commit_sha == build.commit_sha for other in remaining):
        database.session.execute(delete(WebsiteHealth).where(WebsiteHealth.slug == customer.slug, WebsiteHealth.commit_sha == build.commit_sha))
    if not remaining:
        database.session.execute(delete(WebsiteImageQuality).where(WebsiteImageQuality.customer_id == customer.id))
        database.session.execute(delete(PreviewTicket).where(PreviewTicket.customer_id == customer.id))
        database.session.execute(delete(WebsiteHealth).where(WebsiteHealth.slug == customer.slug))
        customer.preview_status = "PENDING"
        customer.demo_first_published_at = customer.demo_expires_at = customer.demo_retired_at = None
    update_id = build.update_request_id
    database.session.execute(delete(Job).where(Job.id.in_(identifiers)))
    database.session.execute(delete(WebsiteBuild).where(WebsiteBuild.id == build.id))
    if update_id:
        database.session.execute(delete(UpdateRequest).where(UpdateRequest.id == update_id))


def other_customer_builds(build):
    return list(database.session.scalars(select(WebsiteBuild).where(WebsiteBuild.customer_id == build.customer_id, WebsiteBuild.id != build.id)))
