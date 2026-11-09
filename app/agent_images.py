import hashlib

from app.agent_files import AgentFileError


def image_inputs(workspace, brief):
    if not brief.get("portal_request"):
        return []
    files = workspace.files()
    result = []
    for entry in brief.get("mail_attachments", []):
        if entry.get("content_type") not in {"image/png", "image/jpeg", "image/webp", "image/gif"}:
            continue
        name = entry.get("path")
        content = files.get(name)
        if content is None or hashlib.sha256(content).hexdigest() != entry.get("sha256"):
            raise AgentFileError("Das freigegebene Bild ist nicht unverändert im Website-Workspace verfügbar")
        result.append(workspace.site / name)
    if len(result) > 8:
        raise AgentFileError("Zu viele angehängte Bilder")
    return result
