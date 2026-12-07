import os
from pathlib import Path

from app.build_artifact_files import write_artifact_file
from app.website_project_files import project_configuration


def template_files(template):
    for directory, folders, names in os.walk(template):
        folders[:] = sorted(name for name in folders if name not in {"node_modules", "dist", ".git", ".vite"})
        for name in sorted(names):
            yield Path(directory) / name


def initialize_website_project(directory, update=False):
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=True)
    template = Path(__file__).with_name("website_template")
    for path in template_files(template):
        if not path.is_file():
            continue
        target = directory / path.relative_to(template)
        if target.is_symlink():
            raise ValueError("Website-Projektvorlage darf keine Verknüpfungen überschreiben")
        name = path.relative_to(template).as_posix()
        protected = name in project_configuration or name.startswith("scripts/")
        framework = name in {"src/main.tsx", "src/route-loader.tsx"}
        if target.exists() and (not update or not (protected or framework)):
            continue
        target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        write_artifact_file(target, path.read_bytes())
    for name in ("src", "public"):
        (directory / name).mkdir(mode=0o700, exist_ok=True)


def check_project_configuration(directory):
    directory = Path(directory)
    template = Path(__file__).with_name("website_template")
    for path in template_files(template):
        if not path.is_file():
            continue
        name = path.relative_to(template).as_posix()
        if name not in project_configuration and not name.startswith("scripts/"):
            continue
        installed = directory / name
        if installed.is_symlink() or not installed.is_file() or installed.read_bytes() != path.read_bytes():
            raise ValueError("Verbindliche Website-Prüfvorgaben wurden verändert: " + name)


def refresh_project_tools(directory):
    template = Path(__file__).with_name("website_template") / "scripts"
    for path in template_files(template):
        target = directory / "scripts" / path.relative_to(template)
        if target.resolve() != target.absolute():
            raise ValueError("Website-Prüfwerkzeuge dürfen keine Verknüpfungen sein")
        target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        write_artifact_file(target, path.read_bytes())
