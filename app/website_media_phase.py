import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app

from app.admin_media_access import AdminMediaAccess
from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.pipeline_round_actions import run_round_action
from app.source_downloads import prepare_source_downloads
from app.source_media_preparation import prepare_source_media
from app.source_panorama_media import prepare_panorama_media
from app.website_initial_media_task import initial_media_task
from app.website_media_goal import run_media_goal
from app.website_media_orders import media_tasks
from app.website_media_parallel import parallel_media
from app.website_planning_state import require_stage
from app.website_project_agents import project_agent_instructions
from app.website_project_materials import prepare_project_materials


def prepare_media_phase(progress, workspace):
    prepare_project_materials(progress)
    for name, action in (
        ("source_media", lambda: prepare_source_media(progress, workspace)),
        ("source_downloads", lambda: prepare_source_downloads(progress, workspace)),
        ("panorama_media", lambda: prepare_panorama_media(progress, workspace)),
    ):
        run_round_action(progress, 9, name, action)
    tasks = media_tasks(require_stage(progress, "MAPPING").get("media_orders", []), progress.state.get("media_library", []), workspace.site)
    records = deepcopy(progress.state.get("media_preparation", {}).get("media", {}))
    records = {task["id"]: records.get(task["id"], {"task": task, "status": "PENDING"}) for task in tasks}
    progress.save("MEDIA_PREPARATION", media_preparation={"model": "gpt-6.1-terra", "parallelism": 64, "media": deepcopy(records)})
    configuration = dict(current_app.config)
    rules = project_agent_instructions(workspace, 9)

    def run(task, update):
        identifier = task["id"]
        original = task["original"]
        directory = workspace.root.parent / "medien" / identifier
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = None
        if original["path"]:
            path = directory / ("original" + Path(original["path"]).suffix)
            write_artifact_file(path, (workspace.site / original["path"]).read_bytes())
        goal = initial_media_task(task, path, directory)
        objective = goal["prompt"] + "\nBeende nach erfolgreicher Erzeugung und Auswahl mit select_medium. Die Umsetzung übernimmt die Einbindung."
        prompt = rules + "\n" + json.dumps({"task": goal, "design": require_stage(progress, "DESIGN")}, ensure_ascii=False)
        task = {**task, "goal": goal}
        update(task=task, prompt=prompt, status="RUNNING", started_at=datetime.now(UTC).isoformat())
        access = AdminMediaAccess(directory, path, update, records[identifier].get("variants", []), goal)
        try:
            approved = run_media_goal(configuration, access, objective, prompt, update)
            update(status="COMPLETED", approved=approved, finished_at=datetime.now(UTC).isoformat())
            return task, approved
        except Exception as error:
            update(status="FAILED", error=str(error), finished_at=datetime.now(UTC).isoformat())
            raise

    parallel_media(progress, tasks, records, run)
    library, bindings = [entry for entry in progress.state.get("media_library", []) if not entry.get("prepared_from")], []
    for task in tasks:
        approved = records[task["id"]]["approved"]
        path = "assets/prepared-" + approved["sha256"][:24] + Path(approved["path"]).suffix
        content = read_artifact_file(Path(approved["path"]), maximum=20 * 1024 * 1024)
        if hashlib.sha256(content).hexdigest() != approved["sha256"]:
            raise ValueError("Ausgewähltes Medium wurde nach der Auswahl verändert")
        workspace.receive_media({path: content})
        entry = {
            **task["original"],
            "path": path,
            "sha256": approved["sha256"],
            "width": approved["width"],
            "height": approved["height"],
            "quality": "APPROVED_PREPARED",
            "source_urls": task["source_urls"],
            "prepared_from": task["original"]["path"] or "favicon",
            "review": approved.get("review"),
        }
        for field in ("original_display", "source_information", "source_content", "source_recovery"):
            entry.pop(field, None)
        library.append(entry)
        bindings.extend({"original_path": original_path, "approved_path": path, "orders": task["orders"]} for original_path in task["original_paths"])
    progress.save("MEDIA_READY", media_library=library, prepared_media_bindings=bindings)
    return {"media_preparation": progress.state.get("media_preparation", {}), "prepared_media_bindings": bindings}
