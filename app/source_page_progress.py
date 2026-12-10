import json
from copy import deepcopy
from threading import RLock
from time import monotonic
from urllib.parse import urldefrag

from flask import current_app, g

from app.database import database
from app.source_errors import SourceUnavailable
from app.source_function_inventory import inventory_digest
from app.source_intent_observations import capture_complete
from app.source_limits import maximum_source_bytes, maximum_source_pages
from app.source_page_checkpoints import SourcePageCheckpoints
from app.source_page_groups import captured_goal_groups
from app.source_page_overview import capture_overview


class SourcePageCoordinator:
    def __init__(self, progress):
        self.progress = progress
        self.application = current_app._get_current_object()
        self.envelope = deepcopy(g.get("job_envelope"))
        self.lock = RLock()
        self.goals = deepcopy(progress.state.get("source_page_goals", {}))
        self.documents = deepcopy(progress.state.get("source_document_goals", {}))
        pipeline = progress.state.get("pipeline", {})
        phase = pipeline.get("rounds", [{}])[-1].get("phases", {}).get("0", {})
        scope = inventory_digest([progress.build_id, pipeline.get("round", 1), progress.state.get("token"), phase.get("retry_generation", 0)])
        self.checkpoints = SourcePageCheckpoints(progress.build_id, pipeline.get("round", 1), scope)
        self.checkpoints.recover("page", self.goals)
        self.checkpoints.recover("document", self.documents)
        self.revision, self.flushed, self.last_flush = 0, -1, 0
        self.overviews = {}
        for document in self.documents.values():
            if document["status"] == "RUNNING":
                document["status"] = "DEFERRED"

    def save(self):
        self.revision += 1

    def persist(self, kind, key):
        with self.lock:
            original = (self.goals if kind == "page" else self.documents)[key]
            record = {name: deepcopy(value) for name, value in original.items() if name != "state" or "state_file" not in original}
        self.checkpoints.publish(kind, key, record)

    def flush(self, force=False):
        with self.lock:
            if self.flushed == self.revision or not force and monotonic() - self.last_flush < 2:
                return
            revision = self.revision
            goals = self.checkpoints.metadata(self.goals)
            documents = self.checkpoints.metadata(self.documents)
            source, audit = capture_overview(self)
        progress = {
            "revision": inventory_digest(goals),
            "total": len(source["pages"]),
            "completed": sum(capture_complete(row) for row in audit["pages"].values()),
        }
        self.progress.save(
            "SOURCE_CAPTURE",
            source_page_goals=goals,
            source_document_goals=documents,
            source_capture_progress=progress,
            source=source,
            original_audit=audit,
            source_intent_policy=self.progress.state.get("source_intent_policy", 1),
        )
        self.flushed, self.last_flush = revision, monotonic()

    def source(self):
        pages, pending, unavailable = [], [], []
        downloads = set()
        for goal in self.goals.values():
            state = goal.get("state", {}).get("source", {})
            unavailable.extend(state.get("unavailable_pages", []))
            if state.get("non_html"):
                downloads.add(goal["url"])
            if goal["status"] not in {"COMPLETED", "UNAVAILABLE"}:
                pending.append(goal["url"])
        for group in captured_goal_groups(self.goals):
            page = deepcopy(group[0][1]["state"]["source"]["pages"][0])
            page["aliases"] = sorted({alias for _, goal in group for alias in goal["state"]["source"]["pages"][0].get("aliases", [])})
            pages.append(page)
        for page in pages:
            for link in page.get("links", []):
                if urldefrag(link["url"])[0] in downloads:
                    link["download"] = True
            for element in page.get("interactive_elements", []):
                attributes = element.get("attributes", {})
                if element.get("tag") == "a" and urldefrag(attributes.get("href", ""))[0] in downloads:
                    attributes["data-original-download"] = "true"
        address = pages[0]["url"] if pages else self.progress.brief["source_url"]
        if len(pages) > maximum_source_pages or len(json.dumps(pages, ensure_ascii=True).encode()) > maximum_source_bytes:
            raise SourceUnavailable("Website-Inhalte überschreiten die begrenzte Seiten- oder Datenmenge")
        source = {"source_url": address, "pages": pages, "capture_pending": pending, "unavailable_pages": unavailable}
        findings = [goal["url"] + ": " + goal["error"] for goal in self.goals.values() if goal.get("error")]
        findings.extend(page["url"] + ": " + error for page in pages for error in page.get("capture_errors", []))
        return {**source, **({"capture_findings": findings} if findings else {})}

    def discovery_source(self):
        pages = [{**group[0][1]["state"]["source"]["pages"][0]} for group in captured_goal_groups(self.goals)]
        return {"source_url": pages[0]["url"] if pages else self.progress.brief["source_url"], "pages": pages}

    def add(self, url):
        key = inventory_digest(url)
        self.goals.setdefault(key, {"url": url, "status": "WAITING", "step": 0, "state": {}})
        return key


class SourcePageProgress:
    def __init__(self, coordinator, key):
        self.coordinator, self.key = coordinator, key
        progress = coordinator.progress
        self.build_id, self.payload, self.brief = progress.build_id, progress.payload, progress.brief
        self.state = {
            "pipeline": deepcopy(progress.state.get("pipeline", {})),
            **deepcopy(coordinator.goals[key]["state"]),
            "source_intent_policy": progress.state.get("source_intent_policy", 1),
        }

    def verify(self, lock=False):
        self.coordinator.progress.verify(False)
        database.session.rollback()

    def save(self, stage, **values):
        self.state.update(values, stage=stage)
        database.session.rollback()
        state = deepcopy({key: value for key, value in self.state.items() if key != "pipeline"})
        record = {"state": state}
        self.coordinator.checkpoints.persist(record)
        with self.coordinator.lock:
            goal = self.coordinator.goals[self.key]
            goal.update(state=state, state_file=record["state_file"])
            self.coordinator.save()
        self.coordinator.persist("page", self.key)

    def finish_step(self, step):
        with self.coordinator.lock:
            self.coordinator.goals[self.key]["step"] = step
        self.save(self.state.get("stage", "SOURCE_CAPTURE"))
