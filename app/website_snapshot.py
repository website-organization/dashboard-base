from app.agent_files import change_set


def saved_response(workspace, original_names):
    files = workspace.files()
    response = {
        "files": [{"path": entry["path"], "content": entry["content"]} for entry in workspace.snapshot() if "content" in entry],
        "delete": sorted(set(original_names) - set(files)),
    }
    change_set(response)
    return response
