import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app

from app.admin_media_access import AdminMediaAccess
from app.admin_media_references import prepare_media_references
from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.website_media_goal import run_media_goal
from app.website_media_parallel import parallel_media
from app.website_project_agents import project_agent_instructions
from app.website_project_results import project_phase_directory


def prepare_admin_media(progress, workspace, plan):
    tasks = []
    for goal in plan["media_goals"]:
        identifier = hashlib.sha256(json.dumps(goal, sort_keys=True).encode()).hexdigest()[:24]
        original = {"path": goal["source"] or ""}
        content = (workspace.site / goal["source"]).read_bytes() if goal["source"] else None
        tasks.append(
            {
                "id": identifier,
                "goal": goal,
                "original": original,
                "sha256": hashlib.sha256(content).hexdigest() if content is not None else None,
                "orders": [{"instruction": goal["prompt"], "original_reference": goal["id"]}],
            }
        )
    records = deepcopy(progress.state.get("media_preparation", {}).get("media", {}))
    records = {task["id"]: records.get(task["id"], {"task": task, "status": "PENDING"}) for task in tasks}
    progress.save("MEDIA_PREPARATION", media_preparation={"model": "gpt-6.1-terra", "parallelism": 64, "media": deepcopy(records)})
    configuration = dict(current_app.config)
    rules = project_agent_instructions(workspace, 9)
    root = project_phase_directory(workspace.directory, 1, 9, 8) / "medien"
    root.mkdir(mode=0o700, exist_ok=True)
    design = progress.state["admin_change"]["design"]

    def run(task, update):
        goal = task["goal"]
        directory = root / task["id"]
        directory.mkdir(mode=0o700, exist_ok=True)
        source = None
        if goal["source"]:
            source = directory / ("original" + Path(goal["source"]).suffix)
            write_artifact_file(source, (workspace.site / goal["source"]).read_bytes())
        references = prepare_media_references(goal, workspace.site, directory)
        objective = goal["prompt"] + "\nErfülle sämtliche Abnahmekriterien: " + json.dumps(goal["acceptance"], ensure_ascii=False)
        objective += (
            "\nDer Medienauftrag endet mit der erfolgreichen Auswahl durch select_medium. "
            "Die spätere Website-Einbindung übernimmt ausschließlich die Umsetzung; sie ist hier keine Abschlussbedingung."
        )
        prompt = (
            rules
            + "\n"
            + json.dumps(
                {
                    "admin_instruction": progress.brief["requested_changes"],
                    "task": goal,
                    "design": design,
                    "references": [{"id": entry["id"], "source": entry["source"]} for entry in references],
                },
                ensure_ascii=False,
            )
        )
        update(task=task, references=references, prompt=prompt, status="RUNNING", started_at=datetime.now(UTC).isoformat())
        access = AdminMediaAccess(directory, source, update, records[task["id"]].get("variants", []), goal, references)
        try:
            approved = run_media_goal(configuration, access, objective, prompt, update)
            update(status="COMPLETED", approved=approved, finished_at=datetime.now(UTC).isoformat())
        except Exception as error:
            update(status="FAILED", error=str(error), finished_at=datetime.now(UTC).isoformat())
            raise

    parallel_media(progress, tasks, records, run)
    bindings = []
    for task in tasks:
        approved = records[task["id"]]["approved"]
        content = read_artifact_file(Path(approved["path"]), maximum=20 * 1024 * 1024)
        if hashlib.sha256(content).hexdigest() != approved["sha256"]:
            raise ValueError("Freigegebenes Medium wurde nach der Prüfung verändert")
        workspace.receive_media({task["goal"]["target"]: content})
        bindings.append(
            {"id": task["goal"]["id"], "original_path": task["goal"]["source"], "approved_path": task["goal"]["target"], "sha256": approved["sha256"]}
        )
    progress.save("MEDIA_READY", prepared_media_bindings=bindings)
    return {"media_preparation": progress.state["media_preparation"], "prepared_media_bindings": bindings}
