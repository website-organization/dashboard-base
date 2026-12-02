from app.agent_files import change_set


def saved_response(workspace, original_names):
    snapshot = workspace.snapshot()
    response = {
        "files": [{"path": entry["path"], "content": entry["content"]} for entry in snapshot if "content" in entry],
        "delete": sorted(set(original_names) - {entry["path"] for entry in snapshot}),
    }
    if not getattr(workspace, "independent", False):
        change_set(response)
    return response
