import hashlib

from app.agent_media import source_media_plan
from app.media_cache import cached_resource_bindings
from app.rebuild_source_projection import planned_original_source
from app.website_validation import SiteValidationError


def inspect_media_assets(progress, workspace):
    source = {**planned_original_source(progress.state), "request_urls": progress.state.get("update_source", {}).get("request_urls", [])}
    plan = source_media_plan(progress.state.get("media_plan", []), source, progress.state.get("response", {"files": [], "delete": []}))
    expected = {entry["path"]: entry for entry in cached_resource_bindings(progress)}
    issues = []
    for entry in plan:
        try:
            path = workspace.site / entry["path"]
            saved = expected.get(entry["path"])
            if not path.is_file() or path.is_symlink() or saved is None:
                issues.append({"path": entry["path"], "code": "media-not-prepared"})
            elif hashlib.sha256(path.read_bytes()).hexdigest() != saved["sha256"]:
                issues.append({"path": entry["path"], "code": "media-bytes-changed"})
        except (ValueError, OSError) as error:
            issues.append({"path": entry["path"], "code": "media-read-failed", "message": str(error)[:2000]})
    if issues:
        raise SiteValidationError({"step": "media", "issues": issues})
    return {"media": "PASSED", "media_files": len(plan)}
