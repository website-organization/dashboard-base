from copy import deepcopy

from app.database import database
from app.job_deferred import JobDeferred
from app.source_booklet_browser import prepare_booklet_browser
from app.source_booklet_replay import booklet_binding
from app.source_function_inventory import inventory_digest
from app.source_model_browser import prepare_model_browser
from app.source_model_labels import model_viewer_evidence_binding, printed_model_evidence
from app.source_model_replay import model_replay_targets


class DocumentProgress:
    def __init__(self, progress, key, state):
        self.coordinator = progress.coordinator
        self.build_id, self.brief, self.payload = progress.build_id, progress.brief, progress.payload
        self.key, self.state = key, deepcopy(state)

    def verify(self, lock=False):
        self.coordinator.progress.verify(False)
        database.session.rollback()

    def save(self, stage, **values):
        self.state.update(values, stage=stage)
        database.session.rollback()
        state = deepcopy(self.state)
        record = {"state": state}
        self.coordinator.checkpoints.persist(record)
        with self.coordinator.lock:
            self.coordinator.documents[self.key].update(state=state, state_file=record["state_file"])
            self.coordinator.save()
        self.coordinator.persist("document", self.key)


def document_bindings(state, kind):
    if kind == "booklet":
        archive = state.get("linked_booklets", {})
        return {
            url: booklet_binding(document, archive)
            for url, document in archive.get("documents", {}).items()
            if document.get("status") == "FLIP_PDF" and document.get("pages")
        }
    bindings = {}
    documents = state.get("linked_model_documents", {}).get("documents", {})
    resources = state.get("linked_model_assets", {}).get("resources", {})
    for url, models in model_replay_targets(state).items():
        printed = printed_model_evidence([resources[model] for model in models], state, documents[url].get("model_information", {}).get("name"))
        bindings[url] = model_viewer_evidence_binding(documents[url], models, printed)
    return bindings


def prepare_page_document_browser(progress, directory, kind):
    if progress.state.get("source_intent_policy") == 1:
        from app.source_document_intents import prepare_document_intents

        prepare_document_intents(progress, kind)
        return
    bindings = document_bindings(progress.state, kind)
    if not bindings:
        return
    field = "linked_booklet_browser" if kind == "booklet" else "linked_model_browser"
    document_field = "linked_booklets" if kind == "booklet" else "linked_model_documents"
    action = prepare_booklet_browser if kind == "booklet" else prepare_model_browser
    coordinator = progress.coordinator
    pages, unavailable, waiting = {}, {}, False
    for url, binding in bindings.items():
        key = inventory_digest({"kind": kind, "binding": binding})
        with coordinator.lock:
            if key not in coordinator.documents:
                state = deepcopy(progress.state)
                state[document_field]["documents"] = {url: state[document_field]["documents"][url]}
                state.pop(field, None)
                coordinator.documents[key] = {"state": state, "status": "DEFERRED"}
            record = coordinator.documents[key]
            running = record["status"] == "RUNNING"
            if record["status"] != "COMPLETED" and not running:
                record["status"] = "RUNNING"
                document = DocumentProgress(progress, key, record["state"])
            else:
                document = None
        if document:
            try:
                action(document, directory)
            except JobDeferred:
                with coordinator.lock:
                    record["status"] = "DEFERRED"
            except BaseException:
                with coordinator.lock:
                    record["status"] = "DEFERRED"
                raise
            else:
                with coordinator.lock:
                    record["status"] = "COMPLETED"
            coordinator.persist("document", key)
        with coordinator.lock:
            browser = record["state"].get(field, {})
            if record["status"] == "COMPLETED":
                pages.update(deepcopy(browser.get("pages", {})))
                unavailable.update(deepcopy(browser.get("unavailable", {})))
            else:
                waiting = True
    identity = inventory_digest(bindings)
    archive = progress.state[document_field]["archive_identity"]
    if kind == "model":
        identity = inventory_digest({"documents": archive, "viewers": bindings})
    progress.save(
        "SOURCE_RESOURCES",
        **{
            field: {
                "source_sha256": identity,
                "documents": archive,
                "pages": pages,
                "unavailable": unavailable,
                "current": None,
                "complete": not waiting,
                "pipeline_round": progress.state.get("pipeline", {}).get("round", 0),
            }
        },
    )
    if waiting:
        raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
