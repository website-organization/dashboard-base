from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Event, Lock
from time import sleep

from flask import current_app, g

from app.database import database
from app.validation_capacity import validation_capacity

tool_executor = ThreadPoolExecutor(max_workers=16, thread_name_prefix="goal-tool")
validation_executor = ThreadPoolExecutor(max_workers=validation_capacity(), thread_name_prefix="goal-validation")
reservation_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="goal-claim")
mutation_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="goal-write")


class GoalToolDispatcher:
    def __init__(self, server, thread_id, reply):
        self.application = current_app._get_current_object()
        self.envelope = deepcopy(g.get("job_envelope"))
        self.observer = g.get("technical_cleanup_observer")
        self.server, self.thread_id, self.reply = server, thread_id, reply
        self.pending, self.lock = set(), Lock()
        self.seen = set()
        self.completed = []
        self.stopped = Event()
        self.queue = server.events[thread_id]

    def verify(self):
        if self.stopped.is_set():
            raise RuntimeError("Werkzeugauftrag wurde beendet")
        if self.observer:
            self.observer()

    def submit(self, message):
        identifier = message["id"]
        name = message["params"]["tool"]
        with self.lock:
            if identifier in self.seen:
                return
            self.seen.add(identifier)
            self.pending.add(identifier)

        def run():
            try:
                with self.application.app_context():
                    if self.envelope:
                        g.job_envelope = self.envelope
                    g.technical_cleanup_observer = self.verify
                    try:
                        result = self.reply(message)
                        with self.lock:
                            self.completed.append({"tool": name, "result": result})
                    finally:
                        database.session.remove()
            except BaseException as error:
                self.queue.put(error)
            finally:
                with self.lock:
                    self.pending.discard(identifier)
                self.queue.put({"method": "runner/tool/completed", "params": {"threadId": self.thread_id}})

        executor = (
            validation_executor
            if name == "validate_implementation"
            else reservation_executor
            if name in {"claim_files", "release_files"}
            else mutation_executor
            if name in {"write_website_files", "prepare_original_texts"}
            else tool_executor
        )
        executor.submit(run)

    def outcomes(self):
        with self.lock:
            return list(self.completed)

    def busy(self):
        with self.lock:
            return bool(self.pending)

    def close(self):
        self.stopped.set()
        while self.busy():
            sleep(0.05)
