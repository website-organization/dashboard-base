import json
import os
from pathlib import Path


def save_resource_checkpoint(directory, entries):
    temporary = Path(directory) / "resources.pending"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w") as output:
        json.dump({"version": 1, "resources": entries}, output, ensure_ascii=True)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, Path(directory) / "resources.json")


def partial_resource_checkpoint(directory, urls):
    path = Path(directory) / "resources.json"
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 1048576:
        raise ValueError("Ungültiger Originaldatei-Zwischenstand")
    result = json.loads(path.read_bytes())
    known = {entry["url"]: entry for entry in result["resources"]}
    if not set(known) <= set(urls):
        raise ValueError("Originaldatei-Zwischenstand enthält fremde Quellen")
    missing = {"status": "UNAVAILABLE", "http_status": None, "reason": "Originaldatei wurde vor dem Prozessende nicht abgeschlossen"}
    return {"version": 1, "resources": [known.get(url, {"url": url, **missing}) for url in urls]}
