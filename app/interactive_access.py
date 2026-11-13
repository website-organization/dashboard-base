from flask import abort
from sqlalchemy import select

from app.database import database
from app.interactive_definition import interactive_control, interactive_slug, interactive_terminal
from app.models import MockRun, MockRunSite, MockSite


def guard_interactive_business(customer):
    site = database.session.scalar(select(MockSite).where(MockSite.target_id == customer.target_id))
    if site is None or site.slug != interactive_slug:
        return
    query = (
        select(MockRun)
        .join(MockRunSite)
        .where(MockRun.active_slot == 1, MockRunSite.slug == interactive_slug)
        .with_for_update(of=MockRun)
        .execution_options(populate_existing=True)
    )
    run = database.session.scalar(query)
    control = interactive_control(run.report) if run else None
    if not run or not control or run.status == "RESETTING" or control["status"] in interactive_terminal | {"CLEANING"}:
        abort(409, "Der interaktive Testlauf ist beendet oder wird bereinigt. Die Daten bleiben nur zur Ansicht erhalten.")
    case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()
    if case.customer_id != customer.id:
        abort(409, "Die Aktion gehört nicht zum zugeordneten interaktiven Testkunden.")
