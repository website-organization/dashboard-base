import fcntl
import hashlib
import os
import stat
import tarfile
from pathlib import Path
from tempfile import NamedTemporaryFile

from flask import current_app

from app.artifact_archive import verified_archive
from app.hosting_allocation import publication_source_directory
from app.website_publication import PublicationUnavailable


def artifact_directory():
    location = current_app.config.get("WEBSITE_ARTIFACT_EXPORT_DIRECTORY")
    if not location:
        raise PublicationUnavailable("Produktiver Artefaktexport ist nicht konfiguriert")
    root = Path(location)
    if root.is_symlink() or not root.is_dir() or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o022:
        raise PublicationUnavailable("Produktiver Artefaktexport benötigt ein geschütztes eigenes Verzeichnis")
    return root


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export_publication(snapshot):
    publication, source = publication_source_directory(snapshot)
    slug = publication["slug"]
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    root = artifact_directory()
    destination = root / slug
    if destination.is_symlink():
        raise PublicationUnavailable("Artefaktexport darf keine Verknüpfung sein")
    destination.mkdir(mode=0o755, exist_ok=True)
    archive = destination / (release + ".tar")
    with (destination / ".export.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if archive.exists() or archive.is_symlink():
            digest = verified_archive(archive, source)
            return {key: publication[key] for key in ["slug", "commit", "sequence", "source_tree"]} | {"archive_sha256": digest}
        temporary = None
        try:
            with NamedTemporaryFile(dir=destination, prefix=".artifact-", delete=False) as output:
                temporary = Path(output.name)
                size, count = 0, 0
                with tarfile.open(fileobj=output, mode="w", format=tarfile.PAX_FORMAT) as package:
                    for path in sorted(source.rglob("*")):
                        metadata = path.lstat()
                        count += 1
                        size += metadata.st_size if stat.S_ISREG(metadata.st_mode) else 0
                        if count > 10000 or size > 256 * 1024 * 1024:
                            raise PublicationUnavailable("Website-Artefakt überschreitet die Exportgrenze")
                        if not stat.S_ISREG(metadata.st_mode) and not stat.S_ISDIR(metadata.st_mode):
                            raise PublicationUnavailable("Website-Artefakte dürfen nur Dateien und Verzeichnisse enthalten")
                        entry = package.gettarinfo(str(path), arcname=str(path.relative_to(source)))
                        entry.uid, entry.gid, entry.uname, entry.gname = 0, 0, "", ""
                        entry.mode = 0o644 if entry.isfile() else 0o755
                        if entry.isfile():
                            with path.open("rb") as stream:
                                package.addfile(entry, stream)
                        else:
                            package.addfile(entry)
                output.flush()
                os.fsync(output.fileno())
                os.fchmod(output.fileno(), 0o644)
            digest = file_digest(temporary)
            if archive.is_symlink() or archive.exists() and (not archive.is_file() or file_digest(archive) != digest):
                raise PublicationUnavailable("Bereits exportierte Website-Version wurde verändert")
            if not archive.exists():
                os.replace(temporary, archive)
                descriptor = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
            return {key: publication[key] for key in ["slug", "commit", "sequence", "source_tree"]} | {"archive_sha256": digest}
        finally:
            if temporary and temporary.exists():
                temporary.unlink()
