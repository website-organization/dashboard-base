import json
import os
import re
import stat
import sys
from pathlib import Path


def report_directory_size(root):
    total = (root / "manifest.json").stat().st_size
    excluded = {"website", "website-code", "node_modules", ".git", ".runner-home"}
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
    return total


if __name__ == "__main__":
    result = {}
    for value in json.load(sys.stdin):
        try:
            result[value] = report_directory_size(Path(value))
        except FileNotFoundError:
            result[value] = 0
    json.dump(result, sys.stdout)
