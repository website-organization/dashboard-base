import hashlib
import os
import stat
from pathlib import Path

from app import source_capture_archive


def replay_captured_response(url, maximum_bytes, html_only, response_metadata):
    capture = source_capture_archive.capture
    if capture is None:
        return None
    with source_capture_archive.capture_lock:
        entry = next((entry for entry in capture["resources"].values() if entry["url"] == url), None)
    if entry is None:
        return None
    from app.source_http import SourceNotHtml, SourceUnavailable

    if entry["bytes"] > maximum_bytes:
        raise SourceUnavailable("Gesicherte Originalantwort überschreitet die Abrufgrenze")
    if html_only and entry["content_type"].partition(";")[0].strip().lower() != "text/html":
        raise SourceNotHtml("Gesicherte Ressource ist keine HTML-Seite")
    path = Path(capture["root"]) / (entry["sha256"] + ".body")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        metadata = os.fstat(source.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size != entry["bytes"] or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
            raise SourceUnavailable("Gesicherte Originalantwort besitzt ungültige Dateieigenschaften")
        content = source.read(maximum_bytes + 1)
    if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
        raise SourceUnavailable("Gesicherte Originalantwort wurde verändert")
    if response_metadata is not None:
        response_metadata["content_disposition"] = entry.get("content_disposition", "")
    return entry["final_url"], entry["content_type"], content
