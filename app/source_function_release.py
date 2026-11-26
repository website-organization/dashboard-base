from app.agent_workspace import agent_workspace
from app.source_function_components import shared_function_components
from app.source_function_forms import function_form_identity
from app.source_function_inventory import inventory_digest
from app.source_function_plan import prepare_source_function_plans


def ensure_function_release_plan(progress, repository):
    if progress.brief.get("update_request_id") or "source_function_policy" not in progress.state:
        return
    if "pipeline" in progress.state:
        return
    components = shared_function_components(repository.root)
    planning = progress.state.get("function_planning", {})
    if planning.get("components_sha256") == inventory_digest(components) and planning.get("form_backend") == function_form_identity(progress.state):
        return
    with agent_workspace(repository.slug, repository.site) as workspace:
        prepare_source_function_plans(progress, workspace, components)
