from sqlalchemy import func, select

from app.admin_test_runs import test_run_record
from app.database import database
from app.models import Job
from app.pagination import requested_page


def unit_history():
    page, size = requested_page()
    filters = [Job.kind == "ADMIN_TEST", Job.payload["suite"].as_string() == "unit"]
    query = select(Job).where(*filters)
    entries = database.session.scalars(query.order_by(Job.id.desc()).offset((page - 1) * size).limit(size)).all()
    active = database.session.scalars(query.where(Job.status.in_({"PENDING", "RUNNING"})).order_by(Job.id)).all()
    return {
        "items": [test_run_record(job) for job in entries],
        "active": [test_run_record(job) for job in active],
        "total": database.session.scalar(select(func.count()).select_from(Job).where(*filters)),
        "page": page,
        "page_size": size,
    }
