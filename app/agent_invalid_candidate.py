import hashlib
import json
import os

from app.agent_templates import template_marker


def unapplied_agent_candidate(workspace, path):
    result = workspace.root / "agent-result.json"
    if result.is_symlink() or not result.is_file() or result.stat().st_uid != os.geteuid() or result.stat().st_size > 2 * 1024 * 1024:
        return None
    try:
        content = result.read_bytes()
        response = json.loads(content)
    except (OSError, ValueError, UnicodeError):
        return None
    if not isinstance(response, dict):
        return None
    pages = response.get("pages", {})
    pages = {path: pages[path]} if isinstance(pages, dict) and isinstance(pages.get(path), list) else {}
    files = response.get("files", [])
    files = [entry for entry in files if isinstance(entry, dict) and entry.get("path") == path] if isinstance(files, list) else []
    if not pages and not files:
        return None
    references = set()
    for lines in [*pages.values(), *(entry.get("lines", []) for entry in files)]:
        if not isinstance(lines, list):
            continue
        for line in lines:
            marker = template_marker.fullmatch(line) if isinstance(line, str) else None
            if marker:
                references.add(marker[1])
    templates = response.get("templates", [])
    templates = [entry for entry in templates if isinstance(entry, dict) and entry.get("name") in references] if isinstance(templates, list) else []
    candidate = {"response_sha256": hashlib.sha256(content).hexdigest(), "pages": pages, "files": files, "templates": templates}
    return candidate if len(json.dumps(candidate, ensure_ascii=False).encode()) <= 65536 else None


def candidate_feedback(workspace, path, feedback):
    candidate = unapplied_agent_candidate(workspace, path)
    return {**feedback, "unapplied_candidate": candidate} if candidate else feedback
