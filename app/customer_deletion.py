from flask import abort
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from app.customer_inventory import customer_query
from app.database import database
from app.interactive_access import guard_interactive_business
from app.job_context import job_query
from app.job_deletion import delete_generation_job
from app.job_deletion_request import request_job_deletion
from app.models import AuditLog, Customer, Job, MailReceipt, MockRunSite, Target, WebsiteBuild


def delete_unstarted_customer(identifier, actor_id):
    customer = database.session.scalar(select(Customer).where(Customer.access_code == identifier))
    if customer is None:
        abort(404, "Kunde nicht gefunden")
    guard_interactive_business(customer)
    customer_id, target_id = customer.id, customer.target_id
    lock_customer(customer_id, target_id)
    builds = list(database.session.scalars(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer_id).order_by(WebsiteBuild.id)))
    if builds:
        row = database.session.execute(job_query().where(WebsiteBuild.id == builds[0].id).order_by(Job.id)).first()
        if row is None:
            abort(409, "Der Website-Auftrag fehlt. Bitte zuerst die Auftragsdaten bereinigen.")
        request_job_deletion(row, [])
        delete_generation_job(row[0].id)
    lock_customer(customer_id, target_id)
    database.session.execute(update(MailReceipt).where(MailReceipt.customer_id == customer_id).values(customer_id=None))
    database.session.execute(update(MockRunSite).where(MockRunSite.customer_id == customer_id).values(customer_id=None))
    database.session.add(AuditLog(actor_id=actor_id, action="DELETE_UNSTARTED_CUSTOMER", entity=customer_id))
    try:
        database.session.execute(delete(Customer).where(Customer.id == customer_id))
        database.session.commit()
    except IntegrityError:
        database.session.rollback()
        abort(409, "Der Kunde besitzt noch verknüpfte Daten und konnte nicht gelöscht werden.")


def lock_customer(customer_id, target_id):
    database.session.execute(select(Target).where(Target.id == target_id).with_for_update())
    database.session.execute(select(Customer).where(Customer.id == customer_id).with_for_update())
    query, category = customer_query()
    if database.session.execute(query.where(Customer.id == customer_id, category == "DEMO_NOT_STARTED")).first() is None:
        abort(409, "Nur Kunden unter „Demoerstellung noch nicht gestartet“ können hier gelöscht werden. Bitte aktualisieren.")
