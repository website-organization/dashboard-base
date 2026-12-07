from sqlalchemy import String, select

from app.database import database
from app.models import Job, WebsiteBuild


def admin_change_job_id(build_id):
    return database.session.scalar(
        select(Job.id)
        .join(WebsiteBuild, Job.payload["update_request_id"].astext == WebsiteBuild.update_request_id.cast(String))
        .where(WebsiteBuild.id == build_id, Job.kind == "UPDATE", Job.payload["admin_change"].as_boolean().is_(True))
        .order_by(Job.id)
        .limit(1)
    )


def lead_directory(directory):
    return directory.parent.parent if directory.parent.name == "admin_aenderungen" else directory.parent


def website_code_directory(directory):
    return lead_directory(directory) / "initiale_vorschau_erstellung" / "website-code"
