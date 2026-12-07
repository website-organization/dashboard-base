import re
from pathlib import Path

from flask import current_app


def delete_generation_exports(build, customer, remaining):
    configured = current_app.config.get("WEBSITE_ARTIFACT_EXPORT_DIRECTORY")
    if not configured or not build.commit_sha or any(other.commit_sha == build.commit_sha for other in remaining):
        return
    root = Path(configured)
    directory = root / customer.slug
    if root.resolve() != root or directory.is_symlink():
        raise ValueError("Artefaktexport benötigt seinen eigenen unverknüpften Ordner")
    for path in directory.glob("*-" + build.commit_sha + ".tar"):
        if not re.fullmatch(r"[0-9]{12}-[a-f0-9]{40}\.tar", path.name) or path.is_symlink() or not path.is_file():
            raise ValueError("Ungültiger zugeordneter Artefaktexport")
        path.unlink()
    if directory.exists() and not any(path.name != ".export.lock" for path in directory.iterdir()):
        (directory / ".export.lock").unlink(missing_ok=True)
        directory.rmdir()
