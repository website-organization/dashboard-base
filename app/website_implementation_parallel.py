from copy import deepcopy
from queue import Empty, Queue
from threading import Event, RLock
from uuid import uuid4

from flask import current_app, g

from app.customer_form_materials import build_customer_form
from app.database import database
from app.goal_executor import GoalExecutor
from app.job_process import check_process_job
from app.pipeline_failure_types import external_failure, round_failures
from app.pipeline_round_actions import record_round_action, record_round_finding
from app.website_file_claims import WebsiteFileClaims
from app.website_generation_recovery import reconcile_generation_errors
from app.website_goal_access import WebsiteGoalAccess
from app.website_goal_entries import prepare_goal_entries
from app.website_goal_prompt import implementation_goal_prompt, implementation_inputs
from app.website_goal_session import run_implementation_goal
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


def implement_pages_in_parallel(progress, workspace, source, pages):
    number = progress.state["pipeline"]["round"]
    prior = progress.state.get("project_generation", {})
    state = deepcopy(prior) if prior.get("round") == number else {"round": number, "completed": [], "goals": {}}
    state.setdefault("goals", {})
    completed = set(state["completed"])
    prepare_goal_entries(workspace, pages, completed)
    pending = [page for page in pages if page["id"] not in completed]
    if not pending:
        state["current_pages"] = []
        progress.save("GENERATING", project_generation=deepcopy(state))
        reconcile_generation_errors(progress, state)
        record_round_action(progress, 2, "generation", "COMPLETED")
        return
    application = current_app._get_current_object()
    configuration, envelope = dict(current_app.config), deepcopy(g.get("job_envelope"))
    updates, stopped, mutation_lock = Queue(), Event(), RLock()
    claims = WebsiteFileClaims(workspace.root)
    state["current_pages"] = [page["id"] for page in pending]
    for page in pending:
        state["goals"][page["id"]] = {"status": "PENDING"}
    progress.save("GENERATING", project_generation=deepcopy(state))
    record_round_action(progress, 2, "generation", "RUNNING")
    requests = {}
    customer_form = build_customer_form(progress.build_id)
    for page in pending:
        inputs = implementation_inputs(progress, source, page, customer_form)
        objective, prompt = implementation_goal_prompt(progress, workspace, page, inputs)
        requests[page["id"]] = (inputs, objective, prompt)

    def run(page):
        with application.app_context():
            if envelope:
                g.job_envelope = deepcopy(envelope)

            def verify():
                if stopped.is_set():
                    raise RuntimeError("Parallele Umsetzung wurde unterbrochen")

            g.technical_cleanup_observer = verify
            inputs, objective, prompt = requests[page["id"]]
            access = WebsiteGoalAccess(workspace, source, page, claims, uuid4().hex, mutation_lock, stopped)
            access.inputs = inputs
            access.protected.update(
                entry["path"]
                for field in ("media_plan", "media_library", "source_downloads")
                for entry in inputs.get(field, [])
                if isinstance(entry.get("path"), str)
            )

            def observe(values):
                updates.put((page["id"], values))

            access.validation_observer = observe
            observe({"status": "RUNNING", "objective": objective, "prompt": prompt})
            try:
                return run_implementation_goal(configuration, workspace, access, objective, prompt, observe)
            finally:
                claims.release(access.owner)
                database.session.remove()

    executor = GoalExecutor()
    futures = {executor.submit(run, page): page for page in pending}
    failed = False
    try:
        while futures or not updates.empty():
            check_process_job()
            changed = False
            try:
                message = updates.get(timeout=0.1)
                while True:
                    identifier, values = message
                    known = state["goals"][identifier]
                    if known.get("status") in {"COMPLETED", "FAILED"}:
                        values = {key: value for key, value in values.items() if key != "status"}
                    if known.get("status") == "COMPLETED":
                        values = {key: value for key, value in values.items() if key not in known or known[key] is None}
                    known.update(values)
                    changed = True
                    message = updates.get_nowait()
            except Empty:
                pass
            for future, page in list(futures.items()):
                if not future.done():
                    continue
                del futures[future]
                try:
                    result = future.result()
                except round_failures as error:
                    if external_failure(error):
                        raise
                    failed = True
                    message = str(error)
                    state["goals"][page["id"]].update(status="FAILED", error=message)
                    issue = {"path": page["path"], "page_id": page["id"], "code": "implementation-failed", "message": message}
                    record_round_finding(progress, 2, "generation", SiteValidationError({"step": "implementation", "issues": [issue]}))
                else:
                    completed.add(page["id"])
                    state["goals"][page["id"]].update(result, status="COMPLETED")
                    state["goals"][page["id"]].pop("error", None)
                state["current_pages"] = [entry["id"] for entry in futures.values()]
                state["completed"] = sorted(completed)
                changed = True
            if changed:
                with mutation_lock:
                    response = saved_response(workspace, progress.state.get("base_names", []))
                progress.save("GENERATING", project_generation=deepcopy(state), response=response)
        reconcile_generation_errors(progress, state)
        record_round_action(progress, 2, "generation", "FAILED" if failed else "COMPLETED")
    finally:
        stopped.set()
        for future in futures:
            future.cancel()
        executor.shutdown(wait=True, cancel_futures=True)
