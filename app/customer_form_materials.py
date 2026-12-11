from sqlalchemy import select

from app.customer_form_submission import customer_form_contract
from app.database import database
from app.mail_errors import MailContextUnavailable
from app.models import Customer, Target, WebsiteBuild


def build_customer_form(build_id):
    recipient = database.session.scalar(
        select(Target.email)
        .join(Customer, Customer.target_id == Target.id)
        .join(WebsiteBuild, WebsiteBuild.customer_id == Customer.id)
        .where(WebsiteBuild.id == build_id)
    )
    try:
        return customer_form_contract(recipient)
    except MailContextUnavailable:
        return None
