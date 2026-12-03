import json
import time
from copy import deepcopy
from datetime import UTC, datetime
from uuid import uuid4

from app.technical_cleanup_records import cleanup_actions, cleanup_owner


class CleanupRecorder:
    def __init__(self, progress):
        self.progress = progress
        number = progress.state["pipeline"]["round"]
        saved = progress.state.get("technical_cleanup", {})
        self.state = deepcopy(saved) if saved.get("outer_round") == number else {"policy": 1, "outer_round": number, "nodes": {}, "run": 0}
        migrated = progress.state.get("technical_cleanup_migration", {})
        if migrated.get("outer_round") == number:
            self.state["previous_findings"] = migrated.get("findings", [])
        for node in self.state["nodes"].values():
            for activity in node.get("activities", []):
                if not activity.get("finished_at"):
                    activity["finished_at"] = activity["observed_at"]
        self.state.update(owner=uuid4().hex, **cleanup_owner())
        self.active = set()
        self.last_observation = 0

    def save(self, **values):
        now = datetime.now(UTC).isoformat()
        self.state["observed_at"] = now
        self.state["updated_at"] = now
        for key in self.active:
            self.state["nodes"][key]["activities"][-1]["observed_at"] = now
        pipeline = deepcopy(self.progress.state["pipeline"])
        record = pipeline["rounds"][-1]["phases"]["7"]
        root = self.state["nodes"].get("0:phase", {})
        status = root.get("status") or ("BLOCKED" if self.state.get("reason") else "RUNNING")
        record.update(
            actions=cleanup_actions(self.state, True),
            status=status,
            started_at=root.get("started_at") or record.get("started_at"),
            finished_at=root.get("finished_at"),
            reason=self.state.get("reason"),
        )
        self.progress.save("TECHNICAL_CLEANUP", technical_cleanup=deepcopy(self.state), pipeline=pipeline, **values)
        self.last_observation = time.monotonic()

    def observe(self):
        if time.monotonic() - self.last_observation >= 1:
            self.save()

    def begin(self, key):
        node = self.state["nodes"].setdefault(key, {"activities": []})
        if key in self.active:
            return node
        now = datetime.now(UTC).isoformat()
        node.update(status="RUNNING", started_at=node.get("started_at") or now, finished_at=None)
        node["activities"].append({"started_at": now, "observed_at": now, "finished_at": None, "owner": self.state["owner"]})
        self.active.add(key)
        self.save()
        return node

    def finish(self, key, status, reason=None, checkpoint=None, persist=True, **data):
        now = datetime.now(UTC).isoformat()
        node = self.state["nodes"][key]
        node.update(status=status, finished_at=now, reason=reason, **data)
        if key in self.active:
            node["activities"][-1].update(observed_at=now, finished_at=now)
            self.active.remove(key)
        if persist:
            self.save(**(checkpoint or {}))

    def not_required(self, key):
        self.state["nodes"][key] = {
            "status": "COMPLETED",
            "started_at": None,
            "finished_at": None,
            "activities": [],
            "reason": "Nicht erforderlich",
        }
        self.save()

    def interrupt(self, reason):
        now = datetime.now(UTC).isoformat()
        for key in self.active:
            node = self.state["nodes"][key]
            node["activities"][-1].update(observed_at=now, finished_at=now)
            node.update(status="BLOCKED", reason=str(reason))
            if trace := node.get("model_trace"):
                trace["error"] = str(reason)
                node["reason"] = json.dumps(trace, ensure_ascii=False)
        self.active.clear()
        self.state["reason"] = str(reason)
        self.state.pop("release", None)
        root = self.state["nodes"].get("0:phase")
        if root:
            root.update(status="BLOCKED", reason=str(reason))
        self.save()
