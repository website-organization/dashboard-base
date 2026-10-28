import hashlib
import os
import stat
import tarfile
from pathlib import PurePosixPath

from app.website_publication import PublicationUnavailable


def stream_digest(source):
    digest = hashlib.sha256()
    for chunk in iter(lambda: source.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def verified_archive(archive, source):
    metadata = archive.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022 or metadata.st_size > 300 * 1024 * 1024:
        raise PublicationUnavailable("Exportiertes Artefakt hat ungültige Dateirechte oder Größe")
    expected = set()
    for path in source.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            expected.add(str(path.relative_to(source)))
        elif not stat.S_ISDIR(mode):
            raise PublicationUnavailable("Freigegebene Veröffentlichung enthält unzulässige Dateien")
    found, names, size = set(), set(), 0
    with tarfile.open(archive, "r:") as package:
        members = package.getmembers()
        if len(members) > 10000:
            raise PublicationUnavailable("Exportiertes Artefakt enthält zu viele Dateien")
        for member in members:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or str(path) != member.name.rstrip("/") or member.name in names:
                raise PublicationUnavailable("Exportiertes Artefakt enthält ungültige Pfade")
            names.add(member.name)
            if member.isdir():
                continue
            size += member.size
            if not member.isfile() or member.name not in expected or size > 256 * 1024 * 1024:
                raise PublicationUnavailable("Exportiertes Artefakt widerspricht der freigegebenen Veröffentlichung")
            with package.extractfile(member) as archived, (source / member.name).open("rb") as current:
                if stream_digest(archived) != stream_digest(current):
                    raise PublicationUnavailable("Bereits exportierte Website-Version wurde verändert")
            found.add(member.name)
    if found != expected:
        raise PublicationUnavailable("Exportiertes Artefakt ist unvollständig")
    with archive.open("rb") as stream:
        return stream_digest(stream)
