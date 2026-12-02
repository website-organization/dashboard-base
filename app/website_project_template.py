from pathlib import Path

from app.build_artifact_files import write_artifact_file
from app.website_project_files import project_configuration


def initialize_website_project(directory):
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=True)
    template = Path(__file__).with_name("website_template")
    for path in sorted(template.rglob("*")):
        if not path.is_file():
            continue
        target = directory / path.relative_to(template)
        if target.is_symlink():
            raise ValueError("Website-Projektvorlage darf keine Verknüpfungen überschreiben")
        if target.exists():
            continue
        target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        write_artifact_file(target, path.read_bytes())
    for name in ("src", "public"):
        (directory / name).mkdir(mode=0o700, exist_ok=True)


def check_project_configuration(directory):
    directory = Path(directory)
    template = Path(__file__).with_name("website_template")
    for path in template.rglob("*"):
        if not path.is_file():
            continue
        name = path.relative_to(template).as_posix()
        if name not in project_configuration and not name.startswith("scripts/"):
            continue
        installed = directory / name
        if installed.is_symlink() or not installed.is_file() or installed.read_bytes() != path.read_bytes():
            raise ValueError("Verbindliche Website-Prüfvorgaben wurden verändert: " + name)
