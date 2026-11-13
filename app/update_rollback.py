import secrets

from sqlalchemy import select

from app.build_fencing import build_publication_guard
from app.build_progress import BuildProgress, build_lock
from app.database import database
from app.interactive_access import guard_interactive_business
from app.models import Customer, PortalAcceptance, UpdateRequest, WebsiteBuild
from app.portal_questions import wait_for_customer
from app.preview_approval_state import latest_build
from app.preview_publish import publish_checked_preview
from app.preview_release import prepare_checked_release
from app.repository_publish import publish_build, published_build
from app.update_queue import update_lock
from app.website_build import runner_options
from app.website_publication import PublicationUnavailable, published_website
from app.website_repository import website_repository


class RollbackProgress(BuildProgress):
    def verify(self, lock=False):
        super().verify(lock)
        build = database.session.get(WebsiteBuild, self.build_id)
        customer = database.session.get(Customer, build.customer_id)
        guard_interactive_business(customer)
        accepted = database.session.scalar(select(PortalAcceptance.id).where(PortalAcceptance.build_id == build.id))
        if not build.update_request_id or latest_build(customer).id != build.id or accepted:
            raise PublicationUnavailable("Nur die eigene neueste, noch nicht angenommene Änderung darf zurückgenommen werden")


def restore_update_source(progress, repository, validate=None):
    recovery = progress.state["recovery"]
    marker = f"Website-Build: {progress.build_id}/{recovery['token']}"
    commit = published_build(repository, marker)
    path = "all_websites/" + repository.slug
    base_tree = repository.git("rev-parse", recovery["base_sha"] + ":" + path)
    if repository.git("merge-base", recovery["base_sha"], recovery["rejected_commit"]) != recovery["base_sha"]:
        raise PublicationUnavailable("Der vorherige Quellstand gehört nicht zur zurückzunehmenden Änderung")
    if repository.git("merge-base", recovery["rejected_commit"], "HEAD") != recovery["rejected_commit"]:
        raise PublicationUnavailable("Die zurückzunehmende Änderung gehört nicht zur aktuellen Website-Historie")
    current_tree = repository.git("rev-parse", "HEAD:" + path)
    expected_tree = base_tree if commit else recovery["rejected_tree"]
    if current_tree != expected_tree:
        raise PublicationUnavailable("Eine zwischenzeitlich geänderte Website darf nicht überschrieben werden")
    if not commit:
        repository.git("restore", "--source=" + recovery["base_sha"], "--staged", "--worktree", "--", path)
        repository.prepare()
        if validate:
            validate(repository, base_tree)
        checks = repository.check_lint(recovery["rejected_commit"])
        progress.save("RESTORING", checks={**progress.state["checks"], **checks})
        commit = publish_build(
            repository,
            marker,
            progress.verify,
            lambda value: progress.save("RESTORING", recovery={**recovery, "commit": value}),
            lambda value: prepare_checked_release(progress, repository, value),
            lambda: build_publication_guard(progress),
        )
    if repository.git("rev-parse", commit + ":" + path) != base_tree:
        raise PublicationUnavailable("Die Rücknahme entspricht nicht dem vorherigen funktionierenden Quellstand")
    publish_checked_preview(progress, repository, commit)
    publication = published_website(repository.slug)
    if not publication or publication["commit"] != commit or publication["source_tree"] != base_tree:
        raise PublicationUnavailable("Die wiederhergestellte Vorschau ist noch nicht bestätigt")
    return {**progress.state["recovery"], "state": "RESTORED", "commit": commit, "publication": publication}


def rollback_portal_update(build_id, failure):
    build = database.session.get(WebsiteBuild, build_id)
    customer = database.session.get(Customer, build.customer_id)
    target_id = customer.target_id
    database.session.rollback()
    with update_lock(target_id), build_lock(build_id):
        progress = RollbackProgress({"build_id": build_id})
        progress.verify(lock=True)
        recovery = progress.state.get("recovery")
        if recovery is None:
            base = progress.state.get("base_sha")
            if not base or not build.commit_sha or not progress.state.get("source_tree"):
                raise PublicationUnavailable("Ein nachgewiesener vorheriger Quellstand für die Rücknahme fehlt")
            recovery = {
                "state": "RESTORING",
                "token": secrets.token_hex(16),
                "base_sha": base,
                "rejected_commit": build.commit_sha,
                "rejected_tree": progress.state["source_tree"],
                "failure": failure,
            }
            progress.save("RESTORING", recovery=recovery)
        if recovery["failure"] != failure:
            raise PublicationUnavailable("Die Rücknahme gehört zu einer anderen fehlgeschlagenen Prüfung")
        if recovery["state"] == "RESTORED":
            update = database.session.get(UpdateRequest, progress.brief["update_request_id"])
            if update.status == "ANSWERED":
                return recovery
        if recovery["state"] != "RESTORED":
            update = database.session.get(UpdateRequest, progress.brief["update_request_id"])
            update.status = "BUILDING"
            database.session.commit()
            with website_repository(progress.brief["slug"], **runner_options()) as repository:
                recovery = restore_update_source(progress, repository)
            progress.save("RESTORED", recovery=recovery)
        active = published_website(progress.brief["slug"])
        if not active or any(active[key] != recovery["publication"][key] for key in ("commit", "sequence", "source_tree")):
            raise PublicationUnavailable("Die bestätigte Rücknahme ist nicht mehr als Vorschau aktiv")
        wait_for_customer(
            {"update_request_id": progress.brief["update_request_id"]},
            "Die Änderung wurde zurückgenommen, weil dadurch Inhalte abgeschnitten oder nicht mehr erreichbar waren. "
            "Ihre bisherige funktionierende Website bleibt erhalten. Was möchten Sie genau ändern? "
            "Bitte beschreiben Sie, welche Bereiche sichtbar bleiben sollen und wie weitere Inhalte erreichbar sein sollen.",
        )
        return recovery
