from flask import abort, g
from sqlalchemy import func, select

from app.database import database
from app.models import LeadAssignment, Target, User

maximum_open_leads = 200
open_lead_statuses = {"NOT_CALLED", "DEFERRED"}


def lock_freelancer():
    user = database.session.scalar(select(User).where(User.id == g.user.id).with_for_update().execution_options(populate_existing=True))
    if user is None or user.role != "FREELANCER":
        abort(403, "Freelancer-Zugriff erforderlich")


def open_lead_count():
    return database.session.scalar(
        select(func.count())
        .select_from(LeadAssignment)
        .join(Target)
        .where(LeadAssignment.freelancer_id == g.user.id, Target.telephone_status.in_(open_lead_statuses))
    )


def assigned_target(target_id):
    target = database.session.scalar(
        select(Target).join(LeadAssignment).where(Target.id == target_id, LeadAssignment.freelancer_id == g.user.id).with_for_update(of=Target)
    )
    if target is None:
        abort(404, "Lead nicht zugewiesen")
    return target
