from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

from flask import g

from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.models import Job, JobLog
from app.planning_progress_files import planning_progress_file

current_planning_tracker = ContextVar("current_planning_tracker", default=None)


class PlanningTracker:
    def __init__(self, progress, key, phase=2):
        self.phase = phase
        self.build_id, self.number, self.key = progress.build_id, progress.state["pipeline"]["round"], key
        self.envelope = g.get("job_envelope")
        job = database.session.get(Job, self.envelope["id"]) if self.envelope else None
        self.job_id, self.sequence = (job.id, job.run_sequence) if job else (None, None)
        self.initial_calls = 0

    @contextmanager
    def bound(self):
        token = current_planning_tracker.set(self)
        previous = g.get("job_envelope")
        if self.envelope:
            g.job_envelope = self.envelope
        try:
            yield
        finally:
            current_planning_tracker.reset(token)
            if previous is None:
                g.pop("job_envelope", None)
            else:
                g.job_envelope = previous

    def update(self, change, event):
        with self.bound():
            check_job_lease(lock=True)
            with planning_progress_file(self.build_id, self.number, self.phase) as value:
                scope = value["scopes"].setdefault(self.key, {"model_calls": []})
                change(scope)
                value["updated_at"] = datetime.now(UTC).isoformat()
            if self.envelope:
                database.session.add(JobLog(job_id=self.job_id, event=f"{'TEST_PLANNING' if self.phase == 4 else 'PLANNING'}:{self.key}:{event}"))
            database.session.commit()

    def start(self):
        def change(scope):
            self.initial_calls = len(scope.get("model_calls", []))
            scope.update(
                status="RUNNING",
                started_at=scope.get("started_at") or datetime.now(UTC).isoformat(),
                finished_at=None,
                job_id=self.job_id,
                run_sequence=self.sequence,
                step="Seitendaten und gespeicherten Prüfplan zuordnen" if self.phase == 4 else "Gespeicherten Plan und Wiederverwendung vorbereiten",
                error=None,
            )

        self.update(change, "STARTED")
        return self

    def finish(self, state):
        entry = state.get("pages", {}).get(self.key, {})
        failed = state.get("failed_attempts", {}).get(self.key)
        waiting = next(
            (
                item
                for item in state.get("pending_dependencies", [])
                if str(item["page_index"]) == self.key or item["page_index"] is None and self.key == "global"
            ),
            None,
        )
        status = "FAILED" if failed else "PLANNED" if entry.get("status") == "PLANNED" else "WAITING" if waiting else "BLOCKED"

        def change(scope):
            reused = status == "PLANNED" and len(scope.get("model_calls", [])) == self.initial_calls
            scope.update(
                status=status,
                finished_at=datetime.now(UTC).isoformat(),
                reused=reused,
                step="Gespeicherten Plan wiederverwendet" if reused else "Plan erstellt" if status == "PLANNED" else "Planung benötigt Klärung",
                error=failed.get("validation_error") if failed else None,
            )

        self.update(change, status)

    @contextmanager
    def model_call(self, correction):
        identifier = []

        def begin(scope):
            calls = scope.setdefault("model_calls", [])
            identifier.append(len(calls))
            calls.append(
                {
                    "number": len(calls) + 1,
                    "kind": "CORRECTION" if correction else "DRAFT",
                    "status": "RUNNING",
                    "started_at": datetime.now(UTC).isoformat(),
                    "finished_at": None,
                    "error": None,
                    "feedback": None,
                    "model": "gpt-6.1-sol",
                    "effort": "medium",
                    "job_id": self.job_id,
                    "run_sequence": self.sequence,
                }
            )
            scope["step"] = "Planantwort wird korrigiert" if correction else "Planentwurf wird erstellt"

        self.update(begin, "MODEL_STARTED")
        error = None
        try:
            yield
        except BaseException as failure:
            error = failure
            raise
        finally:
            if not isinstance(error, JobLeaseLost):

                def end(scope):
                    scope["model_calls"][identifier[0]].update(
                        status="FAILED" if error else "COMPLETED",
                        finished_at=datetime.now(UTC).isoformat(),
                        error=str(error)[:2000] if error else None,
                    )
                    scope["step"] = "Modellantwort wird übernommen" if error is None else "Modellaufruf fehlgeschlagen"

                self.update(end, "MODEL_FINISHED")

    def feedback(self, error):
        def change(scope):
            if scope.get("model_calls"):
                scope["model_calls"][-1]["feedback"] = str(error)[:4000]

        self.update(change, "CORRECTION_REQUIRED")
