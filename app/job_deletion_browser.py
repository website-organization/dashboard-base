import json
import re
import shutil
from pathlib import Path

from flask import current_app


def delete_build_browser_files(build_id):
    locations = [current_app.config.get(key) for key in ("MOCK_BROWSER_REQUESTS", "MOCK_BROWSER_RESPONSES")]
    if not any(locations):
        return
    if not all(locations):
        raise ValueError("Browserverzeichnisse sind unvollständig konfiguriert")
    directories = [Path(location) for location in locations]
    identifiers = set()
    for directory in directories:
        if directory.is_symlink() or directory.resolve() != directory:
            raise ValueError("Browserdateien benötigen ein unverknüpftes Verzeichnis")
        for path in directory.glob("*.json"):
            if not re.fullmatch(r"[a-f0-9]{32}\.json", path.name) or path.is_symlink():
                continue
            try:
                value = json.loads(path.read_text())
            except (ValueError, UnicodeError):
                continue
            if isinstance(value, dict) and value.get("build_id") == build_id:
                identifiers.add(path.stem)
    for directory in directories:
        for path in directory.iterdir() if directory.exists() else ():
            if re.split(r"[.-]", path.name, maxsplit=1)[0] not in identifiers:
                continue
            if path.is_symlink():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            elif path.is_file():
                path.unlink()
