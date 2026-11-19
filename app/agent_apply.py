from app.agent_files import AgentFileError
from app.agent_media import source_media_plan
from app.website_validation import SiteValidationError


def apply_agent_response(workspace, source, response):
    workspace.inventory()
    try:
        plan = source_media_plan(response.pop("media", []), source, response)
        workspace.apply(response)
    except AgentFileError as error:
        raise SiteValidationError(
            {"step": "agent-output", "issues": [{"path": error.path, "code": "invalid-file-response", "message": str(error)}]}
        ) from None
    return plan
