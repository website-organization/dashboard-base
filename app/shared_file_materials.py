from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar

from flask import current_app, has_app_context

from app.agent_errors import CodexOutputLimit, CodexTimeout
from app.shared_file_review import assess_shared_file, shared_file_identity, verify_file_coverage
from app.source_function_inventory import inventory_digest

current_file_reviews = ContextVar("current_file_reviews", default=None)
verified_delivery_hashes = ContextVar("verified_delivery_hashes", default=None)
minimum_standalone_file_bytes = 48 * 1024


@contextmanager
def build_file_reviews(progress):
    pages = progress.state.get("source", {}).get("pages", [])
    uses = Counter(url for page in pages for url in {script.get("url") for script in page.get("scripts", [])} if url)
    token = current_file_reviews.set((progress, uses, set()))
    delivery_token = verified_delivery_hashes.set({})
    try:
        yield
    finally:
        verified_delivery_hashes.reset(delivery_token)
        current_file_reviews.reset(token)


def shared_source_entries(context, uses):
    for entry in context.get("prepared_materials", {}).get("original_resource_texts", []):
        if len(set(entry["pages"])) > 1 and entry.get("text"):
            yield entry
    resources = {
        item["source"]["url"]: item["source"]["response"]
        for group in context.get("groups", [])
        if group["kind"] == "RESOURCE"
        for item in group["items"]
        if isinstance(item["source"].get("response"), dict)
    }
    for entry in context.get("capabilities", []):
        source = entry["source"]
        if entry["kind"] != "SCRIPT" or not source.get("text") or uses.get(source.get("url"), 0) < 2:
            continue
        archived = resources.get(source["url"], {})
        if archived.get("status") == "CAPTURED" and all(archived.get(key) for key in ["sha256", "content_type", "final_url"]):
            yield {**{key: archived[key] for key in ["sha256", "content_type", "final_url"]}, "url": source["url"], "text": source["text"]}


def approved_shared_files(context):
    session = current_file_reviews.get()
    if session is None:
        return []
    progress, uses, assessed_pages = session
    settings = current_app.config if has_app_context() else {}
    minimum = settings.get("REBUILD_SHARED_FILE_MINIMUM_BYTES", minimum_standalone_file_bytes)
    maximum = settings.get("REBUILD_SHARED_FILE_MAXIMUM_BYTES")
    custom_limits = "REBUILD_SHARED_FILE_MINIMUM_BYTES" in settings or maximum is not None
    page = context["page_index"]
    results = []
    for entry in shared_source_entries(context, uses):
        identity = shared_file_identity(entry)
        saved = progress.state.get("shared_file_reviews", {})
        if identity not in saved:
            if page in assessed_pages:
                continue
            size = len(entry["text"].encode())
            outside_limits = (maximum is not None and size > maximum) or (context.get("source_capture_complete") is True and size < minimum)
            if not outside_limits or not custom_limits:
                assessed_pages.add(page)
            if outside_limits:
                continue
            progress.verify()
            try:
                record = assess_shared_file(entry)
                stored = {"record": record, "sha256": inventory_digest(record)}
            except (ValueError, CodexOutputLimit, CodexTimeout) as error:
                stored = {"record": None, "sha256": inventory_digest(None), "fallback_reason": str(error)[:1000]}
            progress.save(progress.state["stage"], shared_file_reviews={**saved, identity: stored})
        else:
            stored = saved[identity]
        record = stored["record"]
        if inventory_digest(record) != stored["sha256"] or record and record["identity"] != identity:
            raise ValueError("Gespeicherte Dateiprüfung stimmt nicht mit ihrem unveränderten Original überein")
        if record and record["review"]["complete"] is True and record["review"]["findings"] == []:
            verify_file_coverage(record["analysis"], record["rules"])
            results.append((entry, record))
    return results
