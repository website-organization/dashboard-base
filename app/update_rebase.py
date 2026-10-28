from sqlalchemy import delete

from app.database import database
from app.models import WebsiteAsset, WebsiteBuild
from app.update_queue import UpdateUnavailable


def restart_update(progress, repository):
    previous = progress.state.get("base_sha")
    current = repository.git("rev-parse", "HEAD")
    if not previous or repository.git("merge-base", previous, current) != previous:
        raise UpdateUnavailable("Website-Historie wurde seit dem Änderungsbeginn zurückgesetzt")
    history = progress.state.get("rebase_history", [])
    if len(history) >= 2:
        raise UpdateUnavailable("Website wurde während der Änderung wiederholt gleichzeitig verändert")
    saved = {key: value for key, value in progress.state.items() if key != "rebase_history"}
    progress.verify(lock=True)
    database.session.get(WebsiteBuild, progress.build_id).commit_sha = None
    database.session.execute(delete(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id))
    database.session.flush()
    progress.state = {key: progress.state[key] for key in ["version", "request", "token"]}
    progress.state["rebase_history"] = [*history, saved]
    progress.save("PENDING")


def restore_published_update(progress, commit):
    if not progress.brief.get("update_request_id") or progress.state.get("commit_sha") == commit:
        return
    for saved in progress.state.get("rebase_history", []):
        if saved.get("commit_sha") == commit:
            progress.state = saved
            return
    raise UpdateUnavailable("Veröffentlichter Änderungscommit hat keinen passenden gespeicherten Prüfstand")
