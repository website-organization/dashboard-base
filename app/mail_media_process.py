import base64
import hashlib
import json
import os
import signal
import subprocess
import sys
from contextlib import suppress
from email import policy
from email.parser import BytesParser
from pathlib import Path

from app.media_formats import verified_media
from app.update_context import UpdateAuthorizationError


def message_media(content):
    if not isinstance(content, bytes) or not 0 < len(content) <= 8 * 1024 * 1024:
        raise UpdateAuthorizationError("Begrenzte Nachricht für Medienübernahme erforderlich")
    environment = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}
    process = subprocess.Popen(
        [sys.executable, "-m", "app.mail_media_process"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        output, _ = process.communicate(content, timeout=30)
    except BaseException as error:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
        if isinstance(error, subprocess.TimeoutExpired):
            raise UpdateAuthorizationError("Prüfung der Nachrichtenmedien hat das Zeitlimit überschritten") from None
        raise
    if process.returncode or len(output) > 30 * 1024 * 1024:
        raise UpdateAuthorizationError("Nachrichtenanhänge konnten nicht sicher als Website-Medien übernommen werden")
    try:
        values = json.loads(output)
        if not isinstance(values, list) or len(values) > 16:
            raise ValueError()
        for entry in values:
            if not isinstance(entry, dict) or set(entry) != {"path", "name", "content_type", "sha256", "content"}:
                raise ValueError()
            entry["content"] = base64.b64decode(entry["content"], validate=True)
            if entry["sha256"] != hashlib.sha256(entry["content"]).hexdigest():
                raise ValueError()
        return values
    except (ValueError, TypeError, KeyError):
        raise UpdateAuthorizationError("Medienprüfung lieferte ungültige Nachrichtendaten") from None


def extract_media(content):
    message = BytesParser(policy=policy.default).parsebytes(content)
    values, total, names = [], 0, set()
    if len(content) > 8 * 1024 * 1024 or sum(1 for _ in message.walk()) > 100:
        raise ValueError("Nachricht ist zu groß")
    for part in message.walk():
        if part.is_multipart():
            continue
        if not part.get_filename() and not part.get("Content-ID") and part.get_content_disposition() != "attachment":
            continue
        data = part.get_payload(decode=True)
        extension, mime, data = verified_media(part.get_content_type(), data)
        digest = hashlib.sha256(data).hexdigest()
        name = "assets/mail-" + digest[:24] + extension
        if name in names:
            continue
        total += len(data)
        if total > 20 * 1024 * 1024 or len(values) >= 16:
            raise ValueError("Nachrichtenmedien sind zu groß")
        names.add(name)
        label = str(part.get_filename() or part.get("Content-ID") or "Mediendatei")
        label = "".join(character for character in label if 32 <= ord(character) != 127)[:150]
        values.append({"path": name, "name": label, "content_type": mime, "sha256": digest, "content": base64.b64encode(data).decode("ascii")})
    return values


if __name__ == "__main__":
    try:
        sys.stdout.write(json.dumps(extract_media(sys.stdin.buffer.read(8 * 1024 * 1024 + 1))))
    except Exception:
        raise SystemExit(2) from None
