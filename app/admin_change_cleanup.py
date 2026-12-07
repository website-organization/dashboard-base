from app.admin_change_diff import admin_change_diff
from app.admin_change_technical import ScopedChangeRepository
from app.admin_change_trace import save_change
from app.website_project_cleanup import clean_website_project


def clean_admin_changes(progress, workspace, repository):
    state = progress.state.get("admin_change", {})
    scope = state.get("technical_scope")
    if scope is None:
        scope = {"files": admin_change_diff(progress, workspace)["files"], "existing": sorted(workspace.inventory())}
        save_change(progress, technical_scope=scope)
    return clean_website_project(progress, ScopedChangeRepository(repository, scope), workspace)
