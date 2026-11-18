import json
import os
import re
from pathlib import Path

from app.agent_errors import CodexExecutionError


def native_thread_id(events):
    events.seek(0)
    for _ in range(32):
        line = events.readline(65536)
        if not line:
            break
        try:
            event = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        identifier = event.get("thread_id") if isinstance(event, dict) and event.get("type") == "thread.started" else None
        if isinstance(identifier, str) and re.fullmatch(r"[0-9a-f-]{36}", identifier):
            return identifier
    raise CodexExecutionError("Bildauftrag besitzt keine eindeutige native Job-ID")


def native_image_result(events, authentication, started):
    identifier = native_thread_id(events)
    root = Path(authentication) / "generated_images"
    directory = root / identifier
    if root.is_symlink() or directory.is_symlink():
        raise CodexExecutionError("Natives Bildverzeichnis darf keine Verknüpfung sein")
    candidates = []
    for path in directory.glob("exec-*.png"):
        if path.is_symlink() or not path.is_file() or not re.fullmatch(r"exec-[0-9a-f-]{36}\.png", path.name):
            raise CodexExecutionError("Natives Bild benötigt eine eindeutige reguläre Datei")
        metadata = path.stat()
        if metadata.st_uid == os.geteuid() and metadata.st_mtime >= started - 2 and 0 < metadata.st_size <= 20 * 1024 * 1024:
            candidates.append(path)
    if len(candidates) > 1:
        raise CodexExecutionError("Bildauftrag erzeugte mehrere nicht eindeutig ausgewählte Dateien")
    return {"image_path": str(candidates[0]) if candidates else None, "image_generated": bool(candidates)}
