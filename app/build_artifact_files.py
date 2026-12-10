import fcntl
import hashlib
import json
import os
import stat
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from app.build_artifact_layout import build_artifact_directory, phase_artifact_directory


class ArtifactOwnerMismatch(ValueError):
    pass


def artifact_directory(build_id):
    return build_artifact_directory(build_id)


def read_artifact_file(path, maximum=134217728):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
            raise ValueError("Arbeitsdatei besitzt ungültige Zugriffsrechte")
        if metadata.st_size > maximum:
            raise ValueError("Arbeitsdatei überschreitet ihre Größenbegrenzung")
        content = stream.read(maximum + 1)
    if len(content) > maximum:
        raise ValueError("Arbeitsdatei überschreitet ihre Größenbegrenzung")
    return content


def write_artifact_file(path, content):
    with NamedTemporaryFile(dir=path.parent, prefix=".pending-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
            descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        finally:
            temporary.unlink(missing_ok=True)


def json_artifact(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()


@contextmanager
def artifact_manifest(build_id, write=False, create=True, snapshot=False):
    if snapshot and write:
        raise ValueError("Ein Manifest-Snapshot darf nicht verändert werden")
    directory = artifact_directory(build_id) if create else build_artifact_directory(build_id, create=False)
    descriptor = os.open(directory / ".lock", os.O_RDWR | os.O_NOFOLLOW | (os.O_CREAT if create else 0), 0o600)
    with os.fdopen(descriptor, "a+b") as lock:
        metadata = os.fstat(lock.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
            raise ValueError("Auftragssperre benötigt eine private eigene Datei")
        if not snapshot:
            fcntl.flock(lock, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        path = directory / "manifest.json"
        manifest = (
            json.loads(read_artifact_file(path, maximum=134217728 if snapshot else path.stat().st_size))
            if path.exists()
            else {"version": 1, "build_id": build_id, "records": {}}
        )
        if type(manifest.get("version")) is not int or manifest["version"] != 1 or type(manifest.get("build_id")) is not int:
            raise ValueError("Manifest benötigt seine vollständige Auftragskennung")
        if manifest["build_id"] != build_id:
            raise ArtifactOwnerMismatch("Manifest gehört zu einem anderen Auftrag")
        yield directory, manifest
        if write:
            write_artifact_file(path, json_artifact(manifest))


def store_artifact_blob(directory, content, phase=None, number=1):
    digest = hashlib.sha256(content).hexdigest()
    destination = phase_artifact_directory(directory, number, phase) if phase else directory
    path = destination / (digest + ".body")
    if path.exists():
        if read_artifact_file(path) != content:
            raise ValueError("Gesicherte Arbeitsdatei wurde verändert")
    else:
        write_artifact_file(path, content)
    return {"file": path.relative_to(directory).as_posix(), "sha256": digest, "bytes": len(content)}


def load_artifact_blob(directory, reference):
    digest = reference["sha256"]
    if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
        raise ValueError("Arbeitsdatei besitzt keine gültige Prüfsumme")
    relative = Path(reference["file"])
    if relative.name != digest + ".body" or relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Arbeitsdatei verlässt das eigene Auftragsverzeichnis")
    path = directory / relative
    if path.resolve() != path:
        raise ValueError("Arbeitsdatei darf keine Verknüpfungen enthalten")
    content = read_artifact_file(path)
    if len(content) != reference["bytes"] or hashlib.sha256(content).hexdigest() != digest:
        raise ValueError("Arbeitsdatei widerspricht ihrem Manifest")
    return content
