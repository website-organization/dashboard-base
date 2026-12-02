import hashlib
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from io import BytesIO

from flask import current_app
from PIL import Image

from app.mock_browser_files import browser_directories


def read_browser_snapshot_content(current, width, image, checked_at, maximum_height=4096, *, sequence_limit=256):
    name = image["file"]
    sequence = r"([0-9]{3})" if sequence_limit is not None else r"([0-9]{3,9})"
    pattern = re.escape(current["id"]) + "-" + str(width) + "-" + sequence + r"\.jpg"
    match = re.fullmatch(pattern, name) if isinstance(name, str) else None
    if not match or sequence_limit is not None and int(match[1]) >= sequence_limit:
        raise ValueError("Rundgangsbild gehört nicht zum eigenen Browserauftrag und zur angeforderten Ansicht")
    path = browser_directories()[1] / name
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(attributes.st_mode)
            or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"]
            or stat.S_IMODE(attributes.st_mode) != 0o640
        ):
            raise ValueError("Rundgangsbild benötigt eine geschützte eigene Browserdatei")
        if attributes.st_size != image["bytes"] or not 0 < attributes.st_size <= 1048576:
            raise ValueError("Rundgangsbild besitzt keine passende begrenzte Dateigröße")
        issued = datetime.fromisoformat(current["expires_at"]) - timedelta(minutes=15)
        modified = datetime.fromtimestamp(attributes.st_mtime, UTC)
        if not issued - timedelta(seconds=1) <= modified <= checked_at + timedelta(seconds=1):
            raise ValueError("Rundgangsbild gehört nicht zur Laufzeit des eigenen Browserauftrags")
        content = source.read(1048577)
        if len(content) != attributes.st_size or hashlib.sha256(content).hexdigest() != image["sha256"]:
            raise ValueError("Rundgangsbild wurde seit seiner Aufnahme verändert")
    with Image.open(BytesIO(content)) as picture:
        if picture.format != "JPEG" or picture.mode != "RGB" or not 64 <= picture.width <= 4096 or not 64 <= picture.height <= maximum_height:
            raise ValueError("Rundgangsbild besitzt keine gültige tatsächliche RGB-JPEG-Messfläche")
        picture.verify()
    return content


def read_panorama_snapshot(current, width, image, checked_at):
    content = read_browser_snapshot_content(current, width, image, checked_at)
    with Image.open(BytesIO(content)) as picture:
        return picture.convert("RGB")
