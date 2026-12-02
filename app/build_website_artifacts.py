import hashlib
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_workspace import agent_workspace
from app.build_artifact_files import artifact_manifest, json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import phase_artifact_directory, private_artifact_directory
from app.website_pipeline_phases import phase_position


def website_artifact_files(directory):
    records = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or not path.is_file() and not path.is_dir():
            raise ValueError("Website-Ablage darf nur eigene reguläre Dateien enthalten")
        if path.is_file():
            content = read_artifact_file(path)
            records[path.relative_to(directory).as_posix()] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
    return records


def copy_website_artifact(source, destination):
    if source.resolve() != source or not source.is_dir():
        raise ValueError("Vollständiger unverknüpfter Website-Stand fehlt")
    private_artifact_directory(destination.parent)
    backup = destination.with_name("." + destination.name + "-previous")
    if destination.is_symlink() or backup.is_symlink():
        raise ValueError("Website-Ablage darf keine Verknüpfung ersetzen")
    if backup.exists():
        if not destination.exists():
            os.replace(backup, destination)
        else:
            shutil.rmtree(backup)
    with TemporaryDirectory(prefix=".website-pending-", dir=destination.parent) as temporary:
        staged = Path(temporary) / "website"
        shutil.copytree(source, staged, symlinks=True)
        for path in [staged, *staged.rglob("*")]:
            if path.is_symlink() or not path.is_file() and not path.is_dir():
                raise ValueError("Website-Ablage darf nur reguläre Dateien enthalten")
            path.chmod(0o700 if path.is_dir() else 0o600)
        records = website_artifact_files(staged)
        if destination.exists():
            os.replace(destination, backup)
        try:
            os.replace(staged, destination)
        except OSError:
            if backup.exists():
                os.replace(backup, destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)
    return records


def store_website_artifact(progress, workspace, source_tree=None):
    if hasattr(workspace, "inventory"):
        workspace.inventory()
    number = progress.state.get("pipeline", {}).get("round", 1)
    with artifact_manifest(progress.build_id, write=True) as (directory, manifest):
        destination = phase_artifact_directory(directory, number, 3) / "website"
        files = copy_website_artifact(workspace.site, destination)
        previous = manifest.get("websites", {}).get(str(number), {})
        source_tree = source_tree or (previous.get("source_tree") if previous.get("files") == files else None)
        manifest.setdefault("websites", {})[str(number)] = {
            "directory": destination.relative_to(directory).as_posix(),
            "files": files,
            "source_tree": source_tree,
        }


def receive_website_artifact(progress, repository, workspace):
    store_website_artifact(progress, workspace)
    return repository.receive(workspace)


def finalize_website_artifact(build, publication):
    number = (build.review or {}).get("pipeline", {}).get("round", 1)
    with artifact_manifest(build.id, write=True) as (directory, manifest):
        reference = manifest.get("websites", {}).get(str(number))
        if not reference or not reference.get("source_tree") or reference["source_tree"] != publication.get("source_tree"):
            raise ValueError("Finale Vorschau benötigt den vollständig gesicherten geprüften Quellstand")
        expected = phase_artifact_directory(directory, number, 3) / "website"
        if reference["directory"] != expected.relative_to(directory).as_posix() or website_artifact_files(expected) != reference["files"]:
            raise ValueError("Gesicherter Website-Stand wurde seit seiner Prüfung verändert")
        destination = directory.parent / "finale_vorschau"
        files = copy_website_artifact(expected, destination)
        identity = {"build_id": build.id, "round": number, "publication": publication, "files": files}
        write_artifact_file(directory.parent / "finale_vorschau.json", json_artifact(identity))
        manifest["final"] = identity


@contextmanager
def pipeline_workspace(progress, slug, source=None, directory=None):
    with artifact_manifest(progress.build_id) as (root, _):
        directory = phase_artifact_directory(root, progress.state.get("pipeline", {}).get("round", 1), 3)
    with agent_workspace(slug, source, directory) as workspace:
        try:
            yield workspace
        finally:
            pipeline = progress.state.get("pipeline", {})
            if pipeline and phase_position(pipeline) >= phase_position(pipeline, 2):
                store_website_artifact(progress, workspace)
