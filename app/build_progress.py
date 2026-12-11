import hashlib
import json
import secrets
from contextlib import contextmanager
from datetime import UTC, datetime

from flask import g
from sqlalchemy import select, text, update

from app.agent_context import AgentRequestError, build_context
from app.build_steps import updated_build_steps
from app.database import database
from app.models import Job, JobLog, WebsiteAsset, WebsiteBuild
from app.queue import enqueue_build_preview
from app.technical_cleanup_invalidation import invalidate_technical_cleanup


class BuildAlreadyRunning(RuntimeError):
    pass


class JobLeaseLost(RuntimeError):
    pass


def check_job_lease(lock=False):
    envelope = g.get("job_envelope")
    if envelope is None:
        return
    query = select(Job).where(Job.id == envelope["id"])
    job = database.session.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)
    if not job or job.status != "RUNNING" or job.lease_token != envelope["token"] or not job.lease_until or job.lease_until <= datetime.now(UTC):
        raise JobLeaseLost("Auftrag besitzt keine gültige Worker-Lease")


@contextmanager
def build_lock(build_id):
    with database.engine.connect() as connection:
        connection.detach()
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805120, :build_id)"), {"build_id": build_id})
        connection.commit()
        if not acquired:
            raise BuildAlreadyRunning("Website-Build wird bereits bearbeitet")
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805120, :build_id)"), {"build_id": build_id})
                connection.commit()
            except Exception:
                connection.invalidate()
                raise


class BuildProgress:
    def __init__(self, payload):
        self.payload = payload
        self.build_id, self.brief = build_context(payload)
        self.request = hashlib.sha256(json.dumps(self.brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        record = database.session.get(WebsiteBuild, self.build_id)
        self.state = dict(record.review or {})
        if self.state and self.state.get("request") != self.request:
            raise AgentRequestError("Gespeicherter Build gehört zu einer anderen Freigabe")
        if not self.state:
            self.state = {"version": 1, "request": self.request, "token": secrets.token_hex(16)}
            if self.brief.get("admin_change_job_id"):
                from app.website_pipeline_state import initial_pipeline

                self.state.update(independent_website=True, pipeline=initial_pipeline(8), phase_results={}, admin_change={})
            if not self.brief.get("update_request_id"):
                self.state["source_function_policy"] = 1
                self.state["rebuild_plan_policy"] = 1
            self.save("PENDING")
        self._saved_values = dict(self.state)

    @property
    def marker(self):
        return f"Website-Build: {self.build_id}/{self.state['token']}"

    def verify(self, lock=False):
        pending = bool(database.session.new or database.session.dirty or database.session.deleted)
        try:
            database.session.expire_all()
            check_job_lease(lock)
            identifier, current = build_context(self.payload)
            if identifier != self.build_id or current != self.brief:
                raise AgentRequestError("Website-Freigabe wurde während des Builds geändert")
            if not lock and not pending:
                database.session.rollback()
        except Exception:
            database.session.rollback()
            raise

    def save(self, stage, **values):
        self.verify(lock=True)
        if stage != "TECHNICAL_CLEANUP" and "response" in values and values["response"] != self.state.get("response"):
            changed = invalidate_technical_cleanup({**self.state, **values}, "Dateistand nach technischer Freigabe verändert")
            values.update(changed)
        self.state = {**self.state, **values, "stage": stage}
        if "pipeline" in self.state:
            if stage == "ACCEPTANCE_BLOCKED":
                reason = self.state["pipeline"].get("blocked_reason") or self.state.get("source_review") or self.state.get("validation_error")
                reason = reason or "Automatische Abnahme benötigt Klärung."
                self.state["pipeline"] = {**self.state["pipeline"], "status": "BLOCKED", "blocked_reason": str(reason)[:4000]}
                rounds = self.state["pipeline"].get("rounds", [])
                phase = rounds[-1]["phases"].get(str(self.state["pipeline"]["phase"])) if rounds else None
                if phase:
                    phase.update(status="BLOCKED", finished_at=datetime.now(UTC).isoformat())
            if "acceptance" in self.state:
                self.state["acceptance"] = {**self.state["acceptance"], "round": self.state["pipeline"]["round"] - 1}
        self.state["build_steps"] = updated_build_steps(self.state, stage, datetime.now(UTC).isoformat())
        record = database.session.get(WebsiteBuild, self.build_id)
        if record.status != "PUSHED" or stage in {"PENDING", "REPAIR_PENDING", "REPAIRING"}:
            record.status = stage
        fields = set(values) | {"stage", "build_steps", "pipeline", "acceptance"} if self.state.get("independent_website") else None
        if fields is not None:
            fields.update(key for key, value in self.state.items() if getattr(self, "_saved_values", {}).get(key) is not value)
        record.save_review(self.state, updated_fields=fields)
        if values.get("commit_sha"):
            record.commit_sha = values["commit_sha"]
        envelope = g.get("job_envelope")
        if envelope:
            database.session.add(JobLog(job_id=envelope["id"], event=f"BUILD:{stage}"))
        database.session.commit()
        self._saved_values = dict(self.state)

    def complete(self, commit, source_tree=None):
        self.verify(lock=True)
        self.state = {
            **self.state,
            "stage": "PUSHED",
            "commit_sha": commit,
            "source_tree": source_tree or self.state.get("source_tree"),
            "repository_source_tree": source_tree or self.state.get("source_tree"),
            "expected_repository_tree": source_tree or self.state.get("source_tree"),
            "pushed_at": self.state.get("pushed_at") or datetime.now(UTC).isoformat(),
        }
        record = database.session.get(WebsiteBuild, self.build_id)
        record.status, record.commit_sha, record.review = "PUSHED", commit, self.state
        if "pipeline" not in self.state:
            database.session.execute(update(WebsiteAsset).where(WebsiteAsset.build_id == self.build_id).values(content=None))
        enqueue_build_preview(self.build_id)
        envelope = g.get("job_envelope")
        if envelope:
            database.session.add(JobLog(job_id=envelope["id"], event="BUILD:PUSHED"))
        database.session.commit()
