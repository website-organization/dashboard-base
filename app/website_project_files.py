import os
import re
from pathlib import Path

from app.agent_files import AgentFileError, website_path
from app.website_project_imports import project_import_references

project_configuration = {
    "package.json",
    "package-lock.json",
    "vite.config.ts",
    "tsconfig.json",
    "eslint.config.ts",
    ".prettierrc.json",
    ".htmlvalidate.json",
    "justfile",
}
project_directories = {"node_modules", "dist", ".git", ".vite"}


def project_content_files(root):
    root = Path(root)
    result = []
    for directory, folders, names in os.walk(root, followlinks=False):
        parent = Path(directory)
        folders[:] = sorted(name for name in folders if name not in project_directories)
        for name in folders:
            if (parent / name).is_symlink():
                raise AgentFileError("Website-Code darf keine verknüpften Verzeichnisse enthalten")
        for name in sorted(names):
            path = parent / name
            relative = path.relative_to(root).as_posix()
            if relative in project_configuration or relative.startswith("scripts/"):
                continue
            if path.is_symlink() or not path.is_file():
                raise AgentFileError("Website-Code benötigt eigene reguläre Dateien")
            website_path(relative, media=True)
            result.append(path)
    return sorted(result)


def validate_project_imports(root, replacements=None, deleted=()):
    root = Path(root).resolve()
    contents = {path: path.read_bytes() for path in project_content_files(root) if path.relative_to(root).as_posix() not in deleted}
    contents.update({root / name: content for name, content in (replacements or {}).items()})
    for path, content in contents.items():
        if path.suffix not in {".ts", ".tsx", ".css", ".html"}:
            continue
        for reference in project_import_references(path, content):
            if reference.startswith(".") and not (path.parent / reference).resolve().is_relative_to(root):
                raise AgentFileError("Website-Imports müssen innerhalb des eigenen website-code/ bleiben", path.relative_to(root).as_posix())
            if reference.startswith(("//", "/@fs/")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", reference):
                raise AgentFileError("Website-Code darf keine externen Codequellen importieren", path.relative_to(root).as_posix())
