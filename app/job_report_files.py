import os
import re
import stat

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest


def report_file_sizes(build_ids):
    result = {}
    excluded = {"website", "website-code", "node_modules", ".git", ".runner-home"}
    for identifier in set(build_ids):
        total = 0
        try:
            with artifact_manifest(identifier, create=False, snapshot=True) as (root, _):
                total = (root / "manifest.json").stat().st_size
                directories = [path for path in root.iterdir() if re.fullmatch(r"(?:phase|schleife)_\d+(?:_[a-z]+)?", path.name)]
                while directories:
                    directory = directories.pop()
                    if directory.is_symlink():
                        continue
                    with os.scandir(directory) as entries:
                        for entry in entries:
                            if entry.is_dir(follow_symlinks=False):
                                if entry.name not in excluded:
                                    directories.append(directory / entry.name)
                                continue
                            if entry.name.startswith(".") or entry.name.endswith(".lock"):
                                continue
                            try:
                                metadata = entry.stat(follow_symlinks=False)
                            except FileNotFoundError:
                                continue
                            if stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.geteuid():
                                total += metadata.st_size
        except (FileNotFoundError, ArtifactOwnerMismatch):
            pass
        result[identifier] = total
    return result
