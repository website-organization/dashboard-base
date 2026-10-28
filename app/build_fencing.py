from contextlib import contextmanager

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.models import Customer, MailReceipt, Target, UpdateRequest, WebsiteBuild


@contextmanager
def build_publication_guard(progress):
    try:
        customer_id = database.session.scalar(select(WebsiteBuild.customer_id).where(WebsiteBuild.id == progress.build_id))
        target_id = database.session.scalar(select(Customer.target_id).where(Customer.id == customer_id))
        database.session.execute(select(Target).where(Target.id == target_id).with_for_update())
        database.session.execute(select(Customer).where(Customer.id == customer_id).with_for_update())
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.id == progress.build_id).with_for_update())
        if build and build.update_request_id:
            database.session.execute(select(UpdateRequest).where(UpdateRequest.id == build.update_request_id).with_for_update())
            database.session.execute(select(MailReceipt).where(MailReceipt.update_request_id == build.update_request_id).with_for_update())
        progress.verify(lock=True)
        yield
        check_job_lease(lock=True)
        database.session.commit()
    except BaseException:
        database.session.rollback()
        raise
