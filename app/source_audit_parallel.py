from app.database import database
from app.job_deferred import JobDeferred
from app.source_audit_page import capture_original_page
from app.source_audit_storage import stored_original_audit
from app.source_errors import SourceUnavailable
from app.source_function_cleanup import remove_function_request
from app.source_intent_observations import capture_complete


def cancel_pending_original_pages(state, requests):
    pending = list(state.get("currents", {}).values())
    if state.get("current"):
        pending.append(state["current"])
    for current in pending:
        remove_function_request(requests, current["id"])
        state["attempts"].pop(str(current["page_index"]), None)
    state.update(currents={}, current=None)


def capture_original_pages(progress, state, source, requests, responses):
    currents = dict(state.get("currents", {}))
    if state.get("current"):
        currents[str(state["current"]["page_index"])] = state["current"]
    state.update(currents=currents, current=None)
    pending = False
    for index, page in enumerate(source["pages"]):
        key = str(index)
        if key in state["pages"]:
            try:
                stored_original_audit(progress.build_id, state["source_sha256"], index, state["pages"][key])
                if capture_complete(state["pages"][key]):
                    continue
            except (ValueError, TypeError, KeyError, OSError):
                state["pages"].pop(key, None)
                state["complete"] = False
        if key in state.get("failures", {}):
            continue
        if key not in currents and len(currents) >= 64:
            pending = True
            continue
        state["current"] = currents.pop(key, None)
        archive = state["id"]
        try:
            capture_original_page(progress, state, source, index, page, requests, responses)
        except JobDeferred:
            pending = True
            if state["id"] != archive:
                cancel_pending_original_pages(state, requests)
                currents.clear()
                progress.save("SOURCE_AUDIT", original_audit=state)
                raise
        except (ValueError, TypeError, KeyError, OSError, SourceUnavailable) as error:
            database.session.rollback()
            if state.get("current"):
                remove_function_request(requests, state["current"]["id"])
            state["current"] = None
            state["pages"].pop(key, None)
            state.setdefault("failures", {})[key] = {"url": page["url"], "reason": str(error)[:2000]}
        finally:
            if state.get("current"):
                currents[key] = state["current"]
            state["current"] = None
            state["currents"] = currents
            progress.save("SOURCE_AUDIT", original_audit=state)
    if currents or pending:
        raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
