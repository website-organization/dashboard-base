from flask import current_app

from app.agent_cli import generate_changes
from app.agent_files import AgentFileLimitError, AgentResponseError
from app.website_validation import SiteValidationError


def requested_changes(progress, workspace, brief, feedback):
    progress.verify()
    if feedback:
        if progress.state.get("repair_round", 0) >= 2:
            raise SiteValidationError(feedback)
        progress.save("REPAIRING", repair_round=progress.state.get("repair_round", 0) + 1)
    try:
        return generate_changes(
            workspace,
            brief,
            binary=current_app.config["CODEX_BINARY"],
            authentication_directory=current_app.config.get("CODEX_HOME"),
            timeout=current_app.config["CODEX_TIMEOUT"],
        )
    except AgentFileLimitError as error:
        raise SiteValidationError({"step": "agent-output", "issues": [{"path": error.path, "code": "file-limits"}]}) from None
    except AgentResponseError as error:
        raise SiteValidationError(
            {"step": "agent-output", "issues": [{"path": "index.html", "code": "invalid-file-response", "message": str(error)}]}
        ) from None
