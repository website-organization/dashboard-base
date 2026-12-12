import hashlib
import re
from datetime import UTC, datetime, timedelta
from io import BytesIO

from flask import abort
from PIL import Image

from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.build_artifact_layout import build_artifact_directory, private_artifact_directory
from app.panorama_snapshot import read_browser_snapshot_content
from app.website_project_results import project_phases


def evidence_directory(phase, build_id, number):
    return phase / "belege" / f"ansichten-{build_id}-{number}"


def view_image(build_id, number, name):
    if number < 1 or not re.fullmatch(r"[a-f0-9]{32}-(390|1440)-[0-9]{6}\.jpg", name):
        abort(404)
    try:
        directory = build_artifact_directory(build_id, create=False)
        for parent in (directory, directory / f"schleife_{number}"):
            file = evidence_directory(parent / f"phase_{project_phases[4]}", build_id, number) / name
            if file.resolve() == file and file.is_file():
                return read_artifact_file(file, maximum=1048576)
        abort(404)
    except (ValueError, FileNotFoundError):
        abort(404)


def retain_view(proof, view, build_id, number, phase):
    identity = {"id": view["id"], "width": view["width"], "path": view["path"], "build_id": build_id, "round": number}
    if any(proof.get(key) != value for key, value in identity.items()) or proof.get("stop") not in {
        "bottom",
        "time_limit",
        "load_timeout",
        "error",
        "scroll_stalled",
    }:
        raise ValueError("Browserbeleg gehört nicht zur angeforderten Ansicht")
    started, finished = (datetime.fromisoformat(proof[key]) for key in ("started_at", "finished_at"))
    expires = datetime.fromisoformat(view["expires_at"])
    if not expires - timedelta(minutes=15, seconds=1) <= started <= finished <= min(expires, datetime.now(UTC) + timedelta(seconds=5)):
        raise ValueError("Browserbeleg liegt außerhalb seiner Auftragslaufzeit")
    directory = evidence_directory(phase, build_id, number)
    private_artifact_directory(directory.parent)
    private_artifact_directory(directory)
    events = []
    index = 0
    for event in proof["events"]:
        entry = {key: event[key] for key in ("top", "height", "message")}
        if image := event.get("image"):
            content = read_browser_snapshot_content(view, view["width"], image, finished, sequence_limit=None)
            with Image.open(BytesIO(content)) as picture:
                if picture.size != (view["width"], 1000):
                    raise ValueError("Screenshot besitzt die falsche Ansichtsgröße")
            write_artifact_file(directory / image["file"], content)
            entry["image"] = {**image, "index": index, "url": f"/api/jobs/website-builds/{build_id}/inspection/{number}/{image['file']}"}
            index += 1
        events.append(entry)
    result = {key: proof[key] for key in ("started_at", "finished_at", "path", "width", "stop", "diagnostics")}
    error = proof.get("error") or ("Es wurde kein Screenshot erfasst." if not index else None)
    return {**result, "events": events, **({"error": error} if error else {})}


def view_images(browser, directory):
    images = []
    for event in browser["events"]:
        if image := event.get("image"):
            content = read_artifact_file(directory / image["file"], maximum=1048576)
            if hashlib.sha256(content).hexdigest() != image["sha256"]:
                raise ValueError("Screenshot wurde nach seiner Aufnahme verändert")
            images.append(content)
    return images
