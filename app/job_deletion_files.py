import json

from app.admin_change_identity import admin_change_job_id, lead_directory
from app.build_artifact_files import read_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.job_cleanup import remove_owned_directory
from app.job_deletion_browser import delete_build_browser_files
from app.job_deletion_git import restore_deleted_generation
from app.job_deletion_preview import delete_generation_preview
from app.website_project_preview import stop_project_preview


def delete_generation_files(build, remaining, repository=None, checkpoint=None):
    directory = build_artifact_directory(build.id, create=False)
    lead = lead_directory(directory)
    manifest = directory / "manifest.json"
    owner = json.loads(read_artifact_file(manifest, maximum=manifest.stat().st_size)).get("build_id") if manifest.exists() else build.id
    owned = owner == build.id
    if not owned and owner not in {other.id for other in remaining}:
        raise ValueError("Arbeitsverzeichnis hat keine eindeutige Zuordnung zu den verbleibenden Aufträgen")
    if owned:
        stop_project_preview(build.id)
    delete_generation_preview(build, remaining)
    delete_build_browser_files(build.id)
    if checkpoint:
        restore_deleted_generation(repository, build.id, checkpoint)
        if manifest.exists():
            restored_owner = json.loads(read_artifact_file(manifest, maximum=manifest.stat().st_size)).get("build_id")
            if restored_owner != build.id and restored_owner not in {other.id for other in remaining}:
                raise ValueError("Wiederhergestellte Arbeitsdateien gehören zu keinem verbleibenden Auftrag")
            owned = restored_owner == build.id
    if owned:
        retain_code = directory.name == "initiale_vorschau_erstellung" and any(admin_change_job_id(other.id) for other in remaining)
        if retain_code:
            for path in directory.iterdir():
                if path.name != "website-code":
                    remove_owned_directory(path) if path.is_dir() else path.unlink()
        else:
            remove_owned_directory(directory)
    final = lead / "finale_vorschau.json"
    if final.exists() and json.loads(read_artifact_file(final)).get("build_id") == build.id:
        remove_owned_directory(lead / "finale_vorschau")
        final.unlink()
    if not remaining and repository is None:
        remove_owned_directory(lead)
