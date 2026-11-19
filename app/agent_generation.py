from flask import current_app

from app.agent_cli import generate_changes
from app.agent_files import AgentFileLimitError, AgentResponseError, maximum_file_lines, maximum_file_text_bytes, maximum_line_characters
from app.website_validation import SiteValidationError


def requested_changes(progress, workspace, brief, feedback):
    progress.verify()
    brief = {
        "panorama_bindings": progress.state.get("panorama_bindings", []),
        "catalog_bindings": progress.state.get("catalog_bindings", []),
        "map_bindings": progress.state.get("map_bindings", []),
        **brief,
    }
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
        limits = {"bytes": maximum_file_text_bytes, "lines": maximum_file_lines, "longest_line": maximum_line_characters}
        issue = {"path": error.path, "code": "file-limits", "actual": error.actual, "limits": limits}
        raise SiteValidationError({"step": "agent-output", "issues": [issue]}) from None
    except AgentResponseError as error:
        raise SiteValidationError(
            {"step": "agent-output", "issues": [{"path": error.path, "code": "invalid-file-response", "message": str(error)}]}
        ) from None
