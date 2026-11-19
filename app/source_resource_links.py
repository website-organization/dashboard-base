import hashlib

from app.agent_files import AgentFileError
from app.agent_media import media_changes


def bound_resource_links(files, bindings):
    targets = {}
    for entry in bindings:
        try:
            media = media_changes([{"path": entry.get("path"), "url": entry.get("url")}])[0]
        except AgentFileError:
            continue
        content = files.get(media["path"])
        if not content or hashlib.sha256(content).hexdigest() != entry.get("sha256"):
            continue
        address = "https://website.invalid/" + media["path"]
        targets.setdefault(address, set()).add(media["url"])
    return targets


def preserved_link_targets(address, resources):
    return {address, *resources.get(address, ())}
