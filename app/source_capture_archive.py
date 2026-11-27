import hashlib
import json
import os
import secrets
import stat
import threading
from pathlib import Path

capture_limit = 512 * 1024 * 1024
capture_count_limit = 2048
capture = None
capture_lock = threading.Lock()


def private_capture_directory(value):
    root = Path(value)
    metadata = root.lstat()
    if not root.is_absolute() or not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
        raise ValueError("Originalarchiv benötigt ein geschütztes eigenes Verzeichnis")
    if root != root.resolve():
        raise ValueError("Originalarchiv darf keine Pfadverknüpfung enthalten")
    return root


def configure_source_capture(directory):
    global capture
    if capture is not None:
        raise ValueError("Originalarchiv wurde bereits für einen anderen Auftrag geöffnet")
    root = private_capture_directory(directory)
    from app.source_archive_manifest import open_source_archive

    if (root / "index.json").exists():
        _, manifest, _ = open_source_archive(root)
        resources = {entry["key"]: entry for entry in manifest["resources"]}
        capture = {"root": root, "resources": resources, "bytes": manifest["bytes"]}
    else:
        capture = {"root": root, "resources": {}, "bytes": 0}


def capture_source_response(url, final_url, content_type, content, content_disposition=""):
    if capture is None:
        return
    if not isinstance(content, bytes) or len(content) > 20 * 1024 * 1024:
        raise ValueError("Originalarchiv benötigt begrenzte unveränderte Antwortdaten")
    if not isinstance(content_type, str) or len(content_type) > 256:
        raise ValueError("Originalantwort besitzt keinen begrenzten Inhaltstyp")
    if not isinstance(content_disposition, str) or len(content_disposition) > 4096:
        raise ValueError("Originalantwort besitzt keinen begrenzten Download-Dateinamen")
    digest = hashlib.sha256(content).hexdigest()
    identity = {"url": url, "final_url": final_url, "sha256": digest}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    with capture_lock:
        if key in capture["resources"]:
            return
        if len(capture["resources"]) >= capture_count_limit or capture["bytes"] + len(content) > capture_limit:
            raise ValueError("Gesicherter Originalbestand überschreitet seine begrenzte Dateimenge")
        target = capture["root"] / (digest + ".body")
        if target.exists():
            metadata = target.lstat()
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
                raise ValueError("Originalantwort ist nicht unverändert und geschützt gespeichert")
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError("Gesicherte Originalantwort wurde verändert")
        else:
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "wb") as output:
                output.write(content)
        capture["resources"][key] = {
            **identity,
            "key": key,
            "bytes": len(content),
            "content_type": content_type,
            "content_disposition": content_disposition,
        }
        capture["bytes"] += len(content)
        index = {"version": 1, "bytes": capture["bytes"], "resources": list(capture["resources"].values())}
        temporary = capture["root"] / (secrets.token_hex(16) + ".pending")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "w") as output:
            json.dump(index, output, ensure_ascii=True)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, capture["root"] / "index.json")
