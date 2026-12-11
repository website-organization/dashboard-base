import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app

from app.admin_media_access import AdminMediaAccess
from app.build_artifact_files import write_artifact_file
from app.pipeline_round_actions import run_round_action
from app.source_downloads import prepare_source_downloads
from app.source_media_preparation import prepare_source_media
from app.source_panorama_media import prepare_panorama_media
from app.website_design_media_orders import design_media_orders
from app.website_initial_media_task import initial_media_task
from app.website_media_binding import bind_media_results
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
    orders = design_media_orders(require_stage(progress, "DESIGN"), [], {"items": []})
    orders.extend(require_stage(progress, "MAPPING").get("media_orders", []))
    tasks = media_tasks(orders, progress.state.get("media_library", []), workspace.site)
    records = deepcopy(progress.state.get("media_preparation", {}).get("media", {}))
    records = {task["id"]: records.get(task["id"], {"task": task, "status": "PENDING"}) for task in tasks}
    fresh = {identifier for identifier, record in records.items() if not record.get("generation_attempts")}
    for task in tasks:
        if not task.get("skip_reason") and task["id"] in fresh:
            records[task["id"]]["generation_attempts"] = 1
    progress.save("MEDIA_PREPARATION", media_preparation={"model": "gpt-6.1-terra", "parallelism": 64, "media": deepcopy(records)})
    configuration = dict(current_app.config)
    rules = project_agent_instructions(workspace, 9)

    def run(task, update):
        try:
            identifier = task["id"]
            original = task["original"]
            directory = workspace.root.parent / "medien" / identifier
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = None
            if original["path"]:
                path = directory / ("original" + Path(original["path"]).suffix)
                write_artifact_file(path, (workspace.site / original["path"]).read_bytes())
            if task.get("skip_reason"):
                update(status="SKIPPED", error=task["skip_reason"], finished_at=datetime.now(UTC).isoformat())
                return
            if identifier not in fresh:
                update(status="SKIPPED", error="Einziger KI-Versuch bereits gestartet; Original verwenden", finished_at=datetime.now(UTC).isoformat())
                return
            goal = initial_media_task(task, path, directory)
            objective = (
                goal["prompt"] + "\nBeende nach erfolgreicher Erzeugung und Auswahl mit select_medium. Die Umsetzung übernimmt die Einbindung."
            )
            prompt = rules + "\n" + json.dumps({"task": goal, "design": require_stage(progress, "DESIGN")}, ensure_ascii=False)
            task = {**task, "goal": goal}
            update(task=task, prompt=prompt, status="RUNNING", started_at=datetime.now(UTC).isoformat())
            access = AdminMediaAccess(directory, path, update, records[identifier].get("variants", []), goal)
            approved = run_media_goal(configuration, access, objective, prompt, update)
            update(status="COMPLETED", approved=approved, finished_at=datetime.now(UTC).isoformat())
            return task, approved
        except Exception as error:
            from app.job_process import check_process_job

            check_process_job()
            update(status="SKIPPED", error=str(error), finished_at=datetime.now(UTC).isoformat())

    parallel_media(progress, tasks, records, run)
    library, bindings = bind_media_results(tasks, records, workspace, progress.state.get("media_library", []))
    progress.save("MEDIA_READY", media_library=library, prepared_media_bindings=bindings)
    return {
        "media_preparation": progress.state.get("media_preparation", {}),
        "prepared_media_bindings": bindings,
        "media_unavailable": progress.state.get("media_unavailable", []),
    }
