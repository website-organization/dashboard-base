import os
import re
import stat
from pathlib import Path

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest


def report_file_sizes(build_ids):
    result = {}
    excluded = {"website", "website-code", "node_modules", ".git", ".runner-home"}
    for identifier in set(build_ids):
        total = 0
        try:
            with artifact_manifest(identifier, create=False) as (root, _):
                total = (root / "manifest.json").stat().st_size
                directories = [path for path in root.iterdir() if re.fullmatch(r"(?:phase|schleife)_\d+(?:_[a-z]+)?", path.name)]
                for directory in directories:
                    if directory.is_symlink():
                        continue
                    for parent, folders, names in os.walk(directory, followlinks=False):
                        folders[:] = [name for name in folders if name not in excluded and not (Path(parent) / name).is_symlink()]
                        for name in names:
                            if name.startswith(".") or name.endswith(".lock"):
                                continue
                            try:
                                metadata = (Path(parent) / name).lstat()
                            except FileNotFoundError:
                                continue
                            if stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.geteuid():
                                total += metadata.st_size
        except (FileNotFoundError, ArtifactOwnerMismatch):
            pass
        result[identifier] = total
    return result
