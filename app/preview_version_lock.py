import fcntl
import os
import stat
from contextlib import contextmanager

from app.agent_files import website_slug
from app.website_publication import PublicationUnavailable, publication_root


@contextmanager
def preview_version_lock(slug):
    path = publication_root() / ".locks" / (website_slug(slug) + ".lock")
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise PublicationUnavailable("Veröffentlichungssperre der Vorschau fehlt")
    with path.open("rb") as descriptor:
        if not stat.S_ISREG(os.fstat(descriptor.fileno()).st_mode):
            raise PublicationUnavailable("Veröffentlichungssperre ist ungültig")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PublicationUnavailable("Die Vorschau wird gerade aktualisiert. Bitte gleich erneut versuchen.") from None
        try:
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
