from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from queue import Empty, Queue
from secrets import token_hex
from time import sleep

from flask import current_app, g

from app.database import database
from app.goal_capacity import goal_capacity
from app.job_process import check_process_job
from app.mock_browser_files import browser_directories, publish_browser_request
from app.models import Customer, WebsiteBuild
from app.pipeline_failure_types import external_failure, round_failures
from app.preview_address import preview_url
from app.source_function_cleanup import remove_function_request
from app.source_function_files import publish_function_payload
from app.source_function_receipt import read_function_receipt
from app.website_inspection_access import inspection_authorization
from app.website_view_evidence import evidence_directory, retain_view, view_images
from app.website_view_models import evaluate_view


def timestamp():
    return datetime.now(UTC).isoformat()


def publish_views(progress, views, requests, responses, number):
    build = database.session.get(WebsiteBuild, progress.build_id)
    customer = database.session.get(Customer, build.customer_id)
    try:
        for view in views:
            identifier = view["id"]
            if view["browser"].get("finished_at"):
                remove_function_request(requests, identifier)
                continue
            if (responses / (identifier + ".json")).exists() or datetime.fromisoformat(view["expires_at"]) <= datetime.now(UTC):
                continue
            payload = {"scope": "WALK", "path": view["path"], "width": view["width"]}
            task = {
                "kind": "iteration-inspection",
                "id": identifier,
                "build_id": progress.build_id,
                "round": number,
                "slug": customer.slug,
                "origin": preview_url(customer.slug),
                "expires_at": view["expires_at"],
                "payload_sha256": publish_function_payload(requests, identifier, payload),
                "authorization": inspection_authorization(progress, customer, view),
            }
            publish_browser_request(requests, identifier, task)
    finally:
        database.session.remove()


def poll_browser(view, responses, phase, build_id, number):
    identifier, browser = view["id"], view["browser"]
    path = responses / (identifier + ".json")
    if path.exists():
        view["browser"] = retain_view(read_function_receipt(path), view, build_id, number, phase)
    elif datetime.fromisoformat(view["expires_at"]) <= datetime.now(UTC):
        raise ValueError("Der Browserdienst hat innerhalb der Auftragslaufzeit keinen Beleg geliefert.")
    elif not browser.get("started_at") and (path := responses / (identifier + ".progress")).exists():
        progress = read_function_receipt(path)
        if progress["id"] != identifier:
            raise ValueError("Browserfortschritt gehört zu einer anderen Ansicht")
        browser["started_at"] = progress["started_at"]
    else:
        return False
    return True


def run_view_jobs(progress, state, phase, checkpoint):
    requests, responses = browser_directories()
    number, build_id = state["round"], progress.build_id
    views = [view for page in state["pages"] for view in page["views"]]
    renewed = False
    for view in views:
        expired = datetime.fromisoformat(view["expires_at"]) <= datetime.now(UTC)
        if expired and not view["browser"].get("finished_at") and not (responses / (view["id"] + ".json")).exists():
            remove_function_request(requests, view["id"])
            view.update(id=token_hex(16), expires_at=(datetime.now(UTC) + timedelta(minutes=15)).isoformat(), browser={})
            renewed = True
    if renewed:
        checkpoint()
    publish_views(progress, views, requests, responses, number)
    app, envelope = current_app._get_current_object(), deepcopy(g.get("job_envelope"))
    starts = Queue()

    def evaluate(identifier, browser):
        with app.app_context():
            if envelope:
                g.job_envelope = envelope
            g.technical_cleanup_observer = progress.verify
            with goal_capacity():
                started = timestamp()
                starts.put((identifier, started))
                try:
                    text = evaluate_view(browser, view_images(browser, evidence_directory(phase, build_id, number)))
                    result = {"text": text}
                except round_failures as exc:
                    if external_failure(exc):
                        raise
                    result = {"error": str(exc)}
                return {**result, "started_at": started, "finished_at": timestamp()}

    futures = {}
    with ThreadPoolExecutor(max_workers=10, thread_name_prefix="ansicht-luna") as executor:
        while True:
            check_process_job(cached=True)
            changed, cleanup = False, []
            for view in views:
                browser, luna, identifier = view["browser"], view["luna"], view["id"]
                if not browser.get("finished_at"):
                    try:
                        changed |= poll_browser(view, responses, phase, build_id, number)
                    except (KeyError, TypeError, ValueError, OSError) as exc:
                        view["browser"] = {**browser, "finished_at": timestamp(), "error": str(exc)}
                        changed = True
                    browser = view["browser"]
                    if browser.get("finished_at"):
                        cleanup.append(identifier)
                if browser.get("finished_at") and not browser.get("error") and not luna.get("finished_at") and identifier not in futures:
                    futures[identifier] = executor.submit(evaluate, identifier, browser)
            while True:
                try:
                    identifier, started = starts.get_nowait()
                except Empty:
                    break
                next(view for view in views if view["id"] == identifier)["luna"]["started_at"] = started
                changed = True
            for view in views:
                if (future := futures.get(view["id"])) and future.done():
                    view["luna"].update(future.result())
                    del futures[view["id"]]
                    changed = True
            if changed:
                checkpoint()
                for identifier in cleanup:
                    remove_function_request(requests, identifier)
            if all(view["browser"].get("error") or view["luna"].get("finished_at") for view in views):
                break
            sleep(0.25)
