import fcntl
import os
import re
import stat

from app.mock_reset_state import reset_guard
from app.website_artifact import artifact_directory


def remove_mock_archives(case_id):
    with reset_guard(case_id) as (case, _, _):
        directory = artifact_directory() / case.slug
        if directory.is_symlink():
            raise ValueError("Mock-Artefaktexport darf keine Verknüpfung sein")
        if not directory.exists():
            return
        if not directory.is_dir() or directory.stat().st_uid != os.geteuid() or directory.stat().st_mode & 0o022:
            raise ValueError("Mock-Artefaktexport ist nicht geschützt")
        lock = directory / ".export.lock"
        if lock.is_symlink():
            raise ValueError("Mock-Exportsperre darf keine Verknüpfung sein")
        descriptor = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "a") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid():
                raise ValueError("Mock-Exportsperre besitzt einen fremden Dateityp oder Eigentümer")
            os.fchmod(stream.fileno(), 0o600)
            fcntl.flock(stream, fcntl.LOCK_EX)
            files = list(directory.iterdir())
            for path in files:
                if (
                    path.is_symlink()
                    or not path.is_file()
                    or path.stat().st_uid != os.geteuid()
                    or path.stat().st_mode & 0o022
                    or not re.fullmatch(r"[0-9]{12}-[a-f0-9]{40}\.tar|\.export\.lock|\.artifact-[a-z0-9_]+", path.name)
                ):
                    raise ValueError("Mock-Artefaktexport enthält fremde Einträge")
            for path in files:
                path.unlink()
        directory.rmdir()
