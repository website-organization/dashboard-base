import json
import os
from pathlib import Path

from flask import current_app


def browser_directories():
    names = [current_app.config.get("MOCK_BROWSER_REQUESTS"), current_app.config.get("MOCK_BROWSER_RESPONSES")]
    if not all(names):
        raise ValueError("Browser-Prüfer ist nicht konfiguriert")
    directories = [Path(name) for name in names]
    requests = directories[0]
    if not requests.exists() and requests.parent.is_dir() and not requests.parent.is_symlink():
        requests.mkdir(mode=0o770)
    for directory in directories:
        if directory.is_symlink() or not directory.is_dir() or directory.stat().st_mode & 0o007:
            raise ValueError("Geschützte Browser-Prüfverzeichnisse fehlen")
    return directories


def publish_browser_request(directory, identifier, content):
    request, temporary = directory / (identifier + ".json"), directory / (identifier + ".pending")
    if request.is_symlink():
        raise ValueError("Browserauftrag darf keine Verknüpfung sein")
    if request.exists():
        attributes = request.stat()
        if not request.is_file() or attributes.st_uid != os.geteuid() or attributes.st_size > 4096 or attributes.st_mode & 0o027:
            raise ValueError("Browserauftrag ist ungeschützt oder ungültig")
        if json.loads(request.read_text()) != content:
            raise ValueError("Browserauftrag wurde verändert")
        return
    if temporary.is_symlink():
        raise ValueError("Temporärer Browserauftrag darf keine Verknüpfung sein")
    if temporary.exists():
        if not temporary.is_file() or temporary.stat().st_uid != os.geteuid():
            raise ValueError("Fremder temporärer Browserauftrag")
        temporary.unlink()
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    with os.fdopen(descriptor, "w") as output:
        os.fchmod(output.fileno(), 0o640)
        json.dump(content, output)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, request)
