import gzip
import hashlib
import re
from pathlib import Path

from flask import abort

from app.build_artifact_files import read_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.models import WebsiteBuild
from app.website_project_results import project_phase_directory


def current_media_state(review):
    number = str(review.get("pipeline", {}).get("round", 1))
    result = review.get("phase_results", {}).get(number, {}).get("9", {})
    return review.get("media_preparation") or result.get("data", {}).get("media_preparation", {})


def public_media_preparation(build, review):
    result = []
    state = current_media_state(review) or current_media_state(build.review or {})
    for identifier, record in state.get("media", {}).items():
        base = f"/api/jobs/website-builds/{build.id}/media/{identifier}/"
        task = record.get("task", {})
        placements = [place for order in task.get("orders", []) for place in order.get("placements", [])]
        label = task.get("goal", {}).get("title") or (
            " · ".join(str(placements[0].get(key, "")) for key in ("page_id", "location"))
            if placements
            else task.get("original", {}).get("path") or task.get("original", {}).get("url") or identifier
        )
        variants = [
            {
                "id": entry["id"],
                "image_url": base + entry["id"],
                "status": entry["status"],
                "review": entry.get("review"),
                "instruction": entry.get("instruction"),
            }
            for entry in record.get("variants", [])
        ]
        result.append(
            {
                "id": identifier,
                "label": label,
                "status": record.get("status", "PENDING"),
                "instruction": "\n".join(dict.fromkeys(order["instruction"] for order in task.get("orders", []))),
                "original_url": base + "original" if task.get("original", {}).get("path") else "",
                "original_path": task.get("original", {}).get("path", ""),
                "started_at": record.get("started_at"),
                "finished_at": record.get("finished_at"),
                "prompt": record.get("prompt", ""),
                "output": record.get("output"),
                "error": record.get("error"),
                "approved_variant": (record.get("approved") or {}).get("id"),
                "variants": variants,
            }
        )
    return result


def media_preparation_image(build_id, medium_id, variant):
    if build_id > 2147483647 or not re.fullmatch(r"[a-f0-9]{24}", medium_id) or not re.fullmatch(r"original|[1-9][0-9]*", variant):
        abort(404, "Medium fehlt")
    build = database.session.get(WebsiteBuild, build_id)
    if build is None:
        abort(404, "Website-Auftrag fehlt")
    review = build.review or {}
    record = current_media_state(review).get("media", {}).get(medium_id, {})
    if not record:
        abort(404, "Medium fehlt")
    root = project_phase_directory(build_artifact_directory(build_id, create=False), 1, 9, review.get("pipeline", {}).get("policy", 6))
    root = root / "medien" / medium_id
    if variant == "original":
        task = record.get("task", {})
        suffix = Path(task.get("original", {}).get("path", "")).suffix
        path, digest = root / ("original" + suffix), task.get("sha256")
    else:
        entry = next((entry for entry in record.get("variants", []) if entry["id"] == variant), None)
        if entry is None:
            abort(404, "Medienvariante fehlt")
        path, digest = Path(entry["path"]), entry["sha256"]
    if path.parent != root or path.is_symlink() or not path.is_file() or root.resolve() != root:
        abort(404, "Medienvariante nicht verfügbar")
    content = read_artifact_file(path, maximum=20 * 1024 * 1024)
    if hashlib.sha256(content).hexdigest() != digest:
        abort(409, "Medienvariante wurde verändert")
    if path.suffix in {".svg", ".svgz"}:
        return gzip.decompress(content) if content.startswith(b"\x1f\x8b") else content, "image/svg+xml"
    kinds = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".avif": "image/avif"}
    return content, kinds.get(path.suffix, "image/png")
