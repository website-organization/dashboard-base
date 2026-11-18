from pathlib import PurePosixPath


def prompt_snapshot(workspace, brief):
    entries = workspace.snapshot()
    batch = brief.get("generation_batch")
    feedback = brief.get("validation_feedback")
    if not batch and not feedback:
        return entries
    current = set(batch["paths"]) if batch else {issue.get("path") for issue in feedback.get("issues", []) if issue.get("path")}
    visible = current | {"index.html"}
    if batch and batch["start"] > 1:
        visible.add(f"pages/page-{batch['start']}.html")
    prefixes = tuple(str(PurePosixPath(path).with_suffix("")) + delimiter for path in current for delimiter in ["-", ".", "/"])
    result = []
    for entry in entries:
        path = entry["path"]
        if not path.endswith(".html") or path in visible or path.startswith(prefixes):
            result.append(entry)
        else:
            metadata = {key: value for key, value in entry.items() if key != "content"}
            result.append({**metadata, "bytes": len(entry["content"].encode())})
    return result
