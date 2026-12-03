from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from app.media_document import MediaDocument
from app.source_page_scope import original_page_path


def references_media(entry, targets):
    if any(PurePosixPath(target).name in entry["content"] for target in targets):
        return True
    parser = MediaDocument("https://website.invalid/" + entry["path"])
    parser.feed(entry["content"])
    parser.close()
    return any(
        urlsplit(value["url"]).netloc == "website.invalid" and unquote(urlsplit(value["url"]).path.lstrip("/")) in targets for value in parser.media()
    )


def prompt_snapshot(workspace, brief):
    entries = workspace.snapshot()
    protected = {
        name
        for binding in [*brief.get("catalog_bindings", []), *brief.get("map_bindings", []), *brief.get("interaction_bindings", [])]
        for name in binding["files"]
        if name.startswith(binding["prefix"] + "/") and not brief.get("update_request_id")
    }
    if brief.get("independent_website"):
        protected.update(entry["path"] for entry in entries if entry["path"].startswith("source-texts/"))
    entries = [
        {**{key: value for key, value in entry.items() if key != "content"}, "bytes": len(entry["content"].encode()), "prepared": True}
        if entry["path"] in protected and "content" in entry
        else entry
        for entry in entries
    ]
    batch = brief.get("generation_batch")
    feedback = brief.get("validation_feedback")
    if not batch and not feedback:
        return entries
    current = set(batch["paths"]) if batch else {issue.get("path") for issue in feedback.get("issues", []) if issue.get("path")}
    if feedback and not batch:
        targets = {path for path in current if not path.endswith(".html")}
        if targets:
            current.update(entry["path"] for entry in entries if entry["path"].endswith(".html") and references_media(entry, targets))
        current.update({original_page_path(path) for path in current if path.endswith(".html")})
    visible = current | {"index.html"}
    visible.update(binding["path"] for binding in brief.get("panorama_bindings", []) if binding["page"] in current)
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
