import re
import shutil

from app.build_artifact_files import artifact_manifest
from app.job_deletion_browser import delete_build_browser_files
from app.mock_browser_files import browser_directories
from app.source_function_cleanup import remove_function_request
from app.website_phase_git import restore_phase_commit
from app.website_phase_git_recovery import finish_git_restore
from app.website_project_results import project_phase_number, project_phases


def clean_phase_retry_files(progress):
    request = progress.state.get("phase_retry_cleanup")
    if not request:
        return
    number = request["round"]
    policy = progress.state["pipeline"].get("policy", 1)
    if request["phase"] == 0:
        delete_build_browser_files(progress.build_id)
    position = project_phase_number(request["phase"], policy) if policy in {7, 8} else project_phases[request["phase"]]
    if request.get("requests"):
        directories = browser_directories()
        for identifier in request["requests"]:
            for directory in directories:
                remove_function_request(directory, identifier)
    if restore_phase_commit(progress, request):
        progress.save("REPAIR_PENDING", phase_retry_cleanup=None)
        finish_git_restore(progress.build_id)
        return
    with artifact_manifest(progress.build_id, write=True) as (directory, manifest):
        for iteration in directory.iterdir():
            flat_phase = re.fullmatch(r"phase_(\d+)", iteration.name)
            if flat_phase and int(flat_phase[1]) >= position:
                if iteration.is_symlink():
                    raise ValueError("Phasenverzeichnis darf keine Verknüpfung sein")
                shutil.rmtree(iteration)
                continue
            match = re.fullmatch(r"schleife_(\d+)", iteration.name)
            if not match or int(match[1]) < number:
                continue
            if iteration.is_symlink():
                raise ValueError("Phasenverzeichnis darf keine Verknüpfung sein")
            if int(match[1]) > number:
                shutil.rmtree(iteration)
                continue
            for path in iteration.iterdir():
                phase = re.fullmatch(r"phase_(\d+)", path.name)
                if phase and int(phase[1]) >= position:
                    if path.is_symlink():
                        raise ValueError("Phasenergebnisse dürfen keine Verknüpfung sein")
                    shutil.rmtree(path)
        phases = manifest.get("phases", {})
        manifest["phases"] = {
            key: {phase: value for phase, value in entries.items() if int(key) < number or int(phase) < position}
            for key, entries in phases.items()
            if int(key) <= number
        }

        def retained(row):
            references = row.get("_files", {}).values()
            for reference in references:
                flat_phase = re.match(r"phase_(\d+)/", reference["file"])
                if flat_phase and int(flat_phase[1]) >= position:
                    return False
                match = re.match(r"schleife_(\d+)/phase_(\d+)/", reference["file"])
                if match and (int(match[1]) > number or int(match[1]) == number and int(match[2]) >= position):
                    return False
            return True

        for kind, records in manifest.get("records", {}).items():
            manifest["records"][kind] = {key: row for key, row in records.items() if retained(row)}
        manifest["round"] = number
    progress.save("REPAIR_PENDING", phase_retry_cleanup=None)
