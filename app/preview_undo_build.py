from sqlalchemy import select

from app.agent_workspace import agent_workspace
from app.build_progress import BuildProgress
from app.customer_access import customer_access_allowed
from app.database import database
from app.interactive_access import guard_interactive_business
from app.media_references import check_media_references
from app.models import Customer, PortalAcceptance, PortalRequest, WebsiteBuild
from app.portal_access import updates_available
from app.preview_approval_state import latest_build
from app.preview_requirements import build_review_error, required_build_checks
from app.update_queue import UpdateUnavailable
from app.update_rollback import restore_update_source
from app.update_validation import check_updated_website, update_source


class UndoProgress(BuildProgress):
    def verify(self, lock=False):
        super().verify(lock)
        build = database.session.get(WebsiteBuild, self.build_id)
        customer = database.session.get(Customer, build.customer_id)
        guard_interactive_business(customer)
        source = database.session.get(WebsiteBuild, self.state["undo"]["build_id"])
        record = database.session.get(PortalRequest, self.state["undo"]["request_id"])
        recovery = self.state["recovery"]
        accepted = database.session.scalar(select(PortalAcceptance.id).where(PortalAcceptance.build_id == source.id)) if source else True
        if (
            not source
            or source.customer_id != customer.id
            or source.commit_sha != recovery["rejected_commit"]
            or (source.review or {}).get("source_tree") != recovery["rejected_tree"]
            or (source.review or {}).get("base_sha") != recovery["base_sha"]
            or accepted
            or not record
            or record.update_request_id != build.update_request_id
            or record.prompt != f"Letzte Demo-Änderung #{source.id} rückgängig machen."
            or latest_build(customer).id != build.id
            or not customer_access_allowed(customer)
            or build_review_error(source, {"commit": recovery["rejected_commit"], "source_tree": recovery["rejected_tree"]}) is not None
            or not updates_available(customer)
        ):
            raise UpdateUnavailable("Die Demo-Rücknahme ist nicht mehr für diesen aktuellen Stand freigegeben")

    def validate_restored(self, repository, source_tree):
        previous = database.session.get(WebsiteBuild, self.state["undo"]["previous_build_id"])
        build = database.session.get(WebsiteBuild, self.build_id)
        if (
            not previous
            or previous.customer_id != build.customer_id
            or previous.id >= self.state["undo"]["build_id"]
            or previous.status != "PUSHED"
            or (previous.review or {}).get("source_tree") != source_tree
            or any(previous.review.get("checks", {}).get(name) != "PASSED" for name in required_build_checks(previous))
        ):
            raise UpdateUnavailable("Der vorherige Demo-Stand besitzt keinen passenden erfolgreichen Prüfnachweis")
        with agent_workspace(repository.slug, repository.site, directory=repository.root.parent) as workspace:
            workspace.snapshot()
            checks = check_updated_website(workspace, update_source(workspace, ""), restored=True)
            checks.update(check_media_references(workspace))
        self.save("RESTORING", checks={**checks, "media": "PASSED", "formatting": "PASSED"}, restored_source_tree=source_tree)


def restore_demo(payload, repository):
    progress = UndoProgress(payload)
    progress.verify()
    recovery = restore_update_source(progress, repository, progress.validate_restored)
    if recovery["publication"]["source_tree"] != progress.state.get("restored_source_tree"):
        raise UpdateUnavailable("Die veröffentlichte Rücknahme gehört nicht zum geprüften vorherigen Demo-Stand")
    progress.save("RESTORED", recovery=recovery)
    progress.complete(recovery["commit"], recovery["publication"]["source_tree"])
