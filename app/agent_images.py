import hashlib

from app.agent_files import AgentFileError
from app.portal_documents import document_images


def original_content_images(workspace, brief):
    original = brief.get("original_website")
    if not isinstance(original, dict):
        return []
    shared = original.get("shared_values", {})
    media = [shared.get(entry.get("source_ref"), entry) for page in original.get("pages", []) for entry in page.get("media", [])]
    urls = {entry.get("url") for entry in media}
    files, result = workspace.files(), []
    for entry in brief.get("media_library", []):
        if entry.get("source_content") is not True or entry.get("url") not in urls:
            continue
        name = entry.get("path")
        content = files.get(name) if isinstance(name, str) else None
        if content is None or hashlib.sha256(content).hexdigest() != entry.get("sha256"):
            raise AgentFileError("Original-Informationsbild gehört nicht unverändert zum vorbereiteten Medienbestand")
        result.append(workspace.site / name)
        if len(result) > 8:
            raise AgentFileError("Original-Informationsbilder benötigen kleinere vollständige Erstellungsabschnitte")
    if sum(path.stat().st_size for path in result) > 40 * 1024 * 1024:
        raise AgentFileError("Original-Informationsbilder überschreiten die Agent-Eingabegrenze")
    return result


def image_inputs(workspace, brief):
    if not brief.get("portal_request"):
        return original_content_images(workspace, brief)
    files = workspace.files()
    result, pages = [], 0
    for entry in brief.get("mail_attachments", []):
        mime = entry.get("content_type")
        if mime not in {"image/png", "image/jpeg", "image/webp", "image/gif", "application/pdf"}:
            continue
        name = entry.get("path")
        content = files.get(name)
        if content is None or hashlib.sha256(content).hexdigest() != entry.get("sha256"):
            raise AgentFileError("Der freigegebene Anhang ist nicht unverändert im Website-Workspace verfügbar")
        if mime == "application/pdf":
            rendered = document_images(workspace.site / name, workspace.root, 20 - pages)
            result.extend(rendered)
            pages += len(rendered)
        else:
            result.append(workspace.site / name)
    if len(result) - pages > 8 or sum(path.stat().st_size for path in result) > 40 * 1024 * 1024:
        raise AgentFileError("Zu viele oder zu große angehängte Bilder")
    return result
