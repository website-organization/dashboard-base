from app.database import database
from app.domain_progress import publication_context, publication_guard
from app.website_artifact import export_publication


def prepare_domain_artifact(payload):
    _, domain, intent = publication_context(payload)
    if not intent["enabled"]:
        database.session.rollback()
        return
    snapshot = dict(intent["publication"])
    previous = domain.publish_request.get("artifact")
    database.session.rollback()
    artifact = export_publication(snapshot)
    if previous == artifact:
        return
    with publication_guard(payload) as (_, domain, _):
        domain.publish_request = {**domain.publish_request, "artifact": artifact}
