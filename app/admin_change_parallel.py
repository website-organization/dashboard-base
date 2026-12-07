import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from queue import Empty, Queue
from threading import Event, RLock
from uuid import uuid4

from flask import current_app, g

from app.admin_change_access import AdminChangeAccess
from app.admin_change_implementation import admin_implementation_inputs
from app.admin_change_trace import change_time, save_change
from app.build_artifact_files import json_artifact, write_artifact_file
from app.database import database
from app.job_action_required import JobActionRequired
from app.job_process import check_process_job
from app.pipeline_failure_types import external_failure
from app.website_file_claims import WebsiteFileClaims
from app.website_goal_session import run_implementation_goal
from app.website_project_agents import project_agent_instructions
from app.website_project_results import project_phase_directory


def implement_admin_change(progress, workspace, plan):
    application, configuration = current_app._get_current_object(), dict(current_app.config)
    envelope = deepcopy(g.get("job_envelope"))
    state = deepcopy(progress.state.get("admin_change", {}).get("goals", {}))
    updates, stopped, mutation = Queue(), Event(), RLock()
    directory = project_phase_directory(workspace.directory, 1, 2, progress.state["pipeline"]["policy"]) / "goals"
    claims = WebsiteFileClaims(workspace.directory, media=True)
    for number, task in enumerate(plan["goals"], 1):
        state.setdefault(task["id"], {**task, "number": number, "status": "PENDING", "calls": []})
        if state[task["id"]]["status"] == "RUNNING":
            state[task["id"]]["status"] = "PENDING"

    def run(task):
        with application.app_context():
            if envelope:
                g.job_envelope = deepcopy(envelope)
            objective = (
                "Setze ausschließlich die beauftragten Codeänderungen um. Das Goal ist erfüllt, sobald der Code gespeichert und "
                "validate_implementation erfolgreich ist. Technische Bereinigung und Bewertung des Git-Diffs führt der Runner anschließend aus; "
                "fehlender Browserzugriff blockiert dieses Code-Goal nicht.\n\nCodeauftrag:\n" + task["prompt"]
            )
            inputs = admin_implementation_inputs(progress, workspace, task)
            prompt = project_agent_instructions(workspace, 2) + "\n" + json.dumps(inputs, ensure_ascii=False)
            access = AdminChangeAccess(workspace, task, claims, uuid4().hex, mutation, stopped)
            access.allow_media = progress.state["pipeline"]["policy"] == 7
            access.inputs = inputs

            def observe(values):
                updates.put((task["id"], values))

            observe({"status": "RUNNING", "started_at": change_time(), "developer_prompt": prompt})
            try:
                return run_implementation_goal(configuration, workspace, access, objective, prompt, observe)
            finally:
                claims.release(access.owner)
                database.session.remove()

    def persist(identifier, values):
        entry = state[identifier]
        if entry.get("started_at") and "started_at" in values:
            values = {**values, "started_at": entry["started_at"]}
        if entry["status"] in {"COMPLETED", "FAILED"}:
            values = {key: value for key, value in values.items() if key != "status"}
        path = directory / f"goal_{entry['number']}"
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if "turn_prompt" in values:
            entry["calls"].append(
                {
                    "prompt": entry.get("developer_prompt", "") + "\n" + values["turn_prompt"],
                    "started_at": values["turn_started_at"],
                    "status": "RUNNING",
                }
            )
        if "turn_output" in values and entry["calls"]:
            entry["calls"][-1].update(output=values["turn_output"], finished_at=values["turn_finished_at"], status="COMPLETED")
        entry.update({key: value for key, value in values.items() if not key.startswith("turn_")})
        if entry["status"] == "FAILED" and entry["calls"] and entry["calls"][-1]["status"] == "RUNNING":
            entry["calls"][-1].update(status="FAILED", finished_at=entry.get("finished_at"), error=entry.get("error"))
        for number, call in enumerate(entry["calls"], 1):
            target = path / "modellaufrufe" / f"aufruf_{number}"
            target.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_artifact_file(target / "prompt.txt", call["prompt"].encode())
            if "output" in call:
                write_artifact_file(target / "antwort.txt", call["output"].encode())
        write_artifact_file(path / "ergebnis.json", json_artifact(entry))

    save_change(progress, goals=state)
    futures = {}
    interrupted = False
    executor = ThreadPoolExecutor(max_workers=64, thread_name_prefix="admin-change")
    try:
        while True:
            check_process_job()
            completed = {key for key, entry in state.items() if entry["status"] == "COMPLETED"}
            for task in plan["goals"]:
                if state[task["id"]]["status"] == "PENDING" and set(task["depends_on"]) <= completed and len(futures) < 64:
                    state[task["id"]]["status"] = "RUNNING"
                    futures[executor.submit(run, task)] = task["id"]
            changed = False
            try:
                message = updates.get(timeout=0.1)
                while True:
                    persist(*message)
                    changed = True
                    message = updates.get_nowait()
            except Empty:
                pass
            for future, identifier in list(futures.items()):
                if not future.done():
                    continue
                del futures[future]
                try:
                    result = future.result()
                except Exception as error:
                    persist(identifier, {"status": "FAILED", "error": str(error), "finished_at": change_time()})
                    interrupted = external_failure(error)
                    if interrupted:
                        state[identifier]["status"] = "PENDING"
                    raise
                persist(identifier, {**result, "status": "COMPLETED", "finished_at": change_time()})
                changed = True
            if changed:
                with mutation:
                    save_change(progress, goals=state)
            if not futures and updates.empty():
                completed = {key for key, entry in state.items() if entry["status"] == "COMPLETED"}
                if len(completed) == len(state):
                    return state
                if not any(entry["status"] == "PENDING" and set(entry["depends_on"]) <= completed for entry in state.values()):
                    raise JobActionRequired("Änderungs-Goals besitzen unerfüllte Abhängigkeiten")
    finally:
        stopped.set()
        for future in futures:
            future.cancel()
        executor.shutdown(wait=True, cancel_futures=True)
        while not updates.empty():
            persist(*updates.get_nowait())
        for identifier, entry in state.items():
            if entry["status"] == "RUNNING":
                persist(identifier, {"status": "FAILED", "error": "Ausführung nach Goal-Fehler unterbrochen", "finished_at": change_time()})
                if interrupted:
                    entry["status"] = "PENDING"
        save_change(progress, goals=state)
