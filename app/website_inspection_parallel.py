from concurrent.futures import Future
from copy import deepcopy
from queue import Empty, Queue
from threading import Event
from time import monotonic

from flask import current_app, g

from app.database import database
from app.goal_executor import GoalExecutor
from app.inspection_prerequisites import InspectionNotCheckable, uncheckable_inspection, unexecuted_implementation_inspection
from app.job_deferred import JobDeferred
from app.pipeline_failure_types import external_failure, round_failures
from app.pipeline_round_actions import record_round_action
from app.website_inspection_area import inspect_current_area
from app.website_inspection_prompts import inspection_prompt_templates
from app.website_inspection_trace import inspection_recording, save_inspection_trace
from app.website_iteration_context import record_iteration_area
from app.website_project_agents import project_agent_instructions


class InspectionProgress:
    def __init__(self, progress, requests, stopped):
        self.state = {key: deepcopy(progress.state[key]) for key in ("pipeline", "iteration_browser") if key in progress.state}
        self.build_id = progress.build_id
        self.requests, self.stopped = requests, stopped

    def call(self, operation):
        self.verify()
        reply = Future()
        self.requests.put((operation, reply))
        while not reply.done():
            self.stopped.wait(0.1)
            self.verify()
        return reply.result()

    def verify(self):
        if self.stopped.is_set():
            raise RuntimeError("Parallele Prüfung wurde unterbrochen")

    def save(self, stage, **values):
        self.call(lambda progress: progress.save(stage, **values))
        self.state.update(deepcopy(values), stage=stage)


def parallel_inspection(progress, context, workspace, browser_check, areas, inherited):
    rules = project_agent_instructions(workspace, 4)
    application = current_app._get_current_object()
    envelope = deepcopy(g.get("job_envelope"))
    requests, stopped = Queue(), Event()
    number = progress.state["pipeline"]["round"]
    generation = progress.state["pipeline"]["rounds"][-1]["phases"]["4"].get("retry_generation", 0)
    trace = progress.state.get("inspection_model_calls", {})
    if trace.get("round") != number or trace.get("generation") != generation:
        progress.save("PIPELINE_PHASE", inspection_model_calls={"round": number, "generation": generation, "areas": {}})
    pending = {area: label for area, label in inherited["labels"].items() if area not in areas}
    for area in pending:
        record_round_action(progress, 4, "inspection:" + area, "RUNNING")
        save_inspection_trace(progress, area, None, {"prompt_templates": inspection_prompt_templates(area)})

    def run(area, snapshot):
        with application.app_context():
            if envelope:
                g.job_envelope = deepcopy(envelope)
            g.website_inspection_rules = rules
            g.technical_cleanup_observer = snapshot.verify

            def trace(identifier, values):
                snapshot.call(lambda current: save_inspection_trace(current, area, identifier, values))

            try:
                with inspection_recording(trace):
                    if area == "implementation":
                        if unavailable := unexecuted_implementation_inspection(context, inherited[area]):
                            return unavailable
                        return browser_check(snapshot, context, workspace, inherited[area])
                    return inspect_current_area(context, area, pending[area], inherited[area], progress.build_id)
            except InspectionNotCheckable as error:
                partial = progress.state.get("inspection_model_calls", {}).get("progress", {}).get(area, {})
                return uncheckable_inspection(error, inherited[area], partial)
            except round_failures as error:
                if external_failure(error):
                    raise
                message = "Stichprobe konnte nicht vollständig geprüft werden: " + str(error)
                return {
                    "status": "BLOCKED",
                    "evidence": message,
                    "findings": [],
                    "errors": [],
                    "interesting": [],
                    "notes": [],
                    "execution_errors": [{"problem": message, "evidence": message}],
                    "inherited_phase_errors": inherited[area],
                }
            finally:
                database.session.remove()

    executor = GoalExecutor()
    snapshots = {area: InspectionProgress(progress, requests, stopped) for area in pending}
    futures = {area: executor.submit(run, area, snapshots[area]) for area in pending}
    deferred, retry_at = None, None
    try:
        while futures:
            try:
                operation, reply = requests.get(timeout=0.1)
            except Empty:
                pass
            else:
                try:
                    reply.set_result(operation(progress))
                except BaseException as error:
                    reply.set_exception(error)
            for area, future in list(futures.items()):
                if not future.done():
                    continue
                del futures[area]
                try:
                    result = future.result()
                except JobDeferred as error:
                    deferred, retry_at = error, monotonic() + error.delay
                    continue
                calls = progress.state.get("inspection_model_calls", {}).get("areas", {}).get(area, [])
                partial = progress.state.get("inspection_model_calls", {}).get("progress", {}).get(area, {})
                result = {**deepcopy(partial), **result}
                result["model_calls"] = deepcopy(calls)
                areas[area] = result
                record_iteration_area(progress, area, result, {"areas": areas, "instructions": context["instructions"], "sampling_policy": 1})
            if futures and retry_at is not None and monotonic() >= retry_at and "implementation" not in futures:
                futures["implementation"] = executor.submit(run, "implementation", snapshots["implementation"])
                retry_at = None
            if not futures and "implementation" not in areas and deferred:
                raise deferred
    finally:
        stopped.set()
        executor.shutdown(wait=True, cancel_futures=True)
    return areas
