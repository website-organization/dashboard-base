from sqlalchemy import String, and_, cast, or_, select

from app.build_progress import BuildAlreadyRunning
from app.database import database
from app.models import Customer, Job, WebsiteBuild, WebsiteFormMessage


def generation_child_jobs(build):
    messages = select(cast(WebsiteFormMessage.id, String)).where(WebsiteFormMessage.backend_id == build.id)
    customer = database.session.get(Customer, build.customer_id)
    shared = database.session.scalar(
        select(WebsiteBuild.id)
        .where(WebsiteBuild.customer_id == build.customer_id, WebsiteBuild.id != build.id, WebsiteBuild.commit_sha == build.commit_sha)
        .limit(1)
    )
    own = [and_(Job.kind == "WEBSITE_FORM_MAIL", Job.payload["message_id"].astext.in_(messages))]
    if build.commit_sha and not shared:
        own.append(
            and_(
                Job.kind == "WEBSITE_HEALTH",
                Job.payload["slug"].astext == customer.slug,
                Job.payload["mode"].astext == "preview",
                Job.payload["commit"].astext == build.commit_sha,
            )
        )
    children = list(database.session.scalars(select(Job).where(or_(*own)).order_by(Job.id).with_for_update()))
    if any(job.status == "RUNNING" for job in children):
        raise BuildAlreadyRunning("Ein zugehöriger Folgeauftrag wird noch beendet")
    return [job.id for job in children]
