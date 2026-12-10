from concurrent.futures import FIRST_COMPLETED, wait
from contextvars import copy_context
from time import monotonic
from urllib.parse import urldefrag, urlsplit

from app.goal_executor import GoalExecutor
from app.job_deferred import JobDeferred
from app.source_embeds import embedded_document_addresses
from app.source_http import SourceUnavailable
from app.source_limits import maximum_source_requests
from app.source_page_goal import run_source_page_goal
from app.source_page_merge import merge_page_capture
from app.source_page_progress import SourcePageCoordinator

terminal_statuses = {"COMPLETED", "FAILED", "UNAVAILABLE"}


def discover_page_goals(coordinator):
    source = coordinator.discovery_source()
    origin = urlsplit(source["source_url"])
    aliases = {url for page in source["pages"] for url in page.get("aliases", [])}
    known = {goal["url"] for goal in coordinator.goals.values()}
    for page in source["pages"]:
        links = [*page["links"], *({"url": url} for url in embedded_document_addresses(page))]
        links.extend(link for state in page.get("catalog_states", []) for link in state["links"])
        for link in links:
            address = urldefrag(link["url"])[0]
            parsed = urlsplit(address)
            if parsed.scheme not in {"http", "https"} or (parsed.hostname, parsed.port) != (origin.hostname, origin.port):
                continue
            extension = parsed.path.rsplit("/", 1)[-1].rsplit(".", 1)
            if len(extension) == 2 and extension[1].lower() not in {"html", "htm", "php", "asp", "aspx"}:
                continue
            if address in aliases or address in known:
                continue
            if len(coordinator.goals) >= maximum_source_requests:
                raise SourceUnavailable("Website enthält zu viele verknüpfte Seiten")
            coordinator.add(address)
            known.add(address)


def prepare_page_capture(progress, workspace, repository):
    coordinator = SourcePageCoordinator(progress)
    if not coordinator.goals:
        coordinator.add(progress.brief["source_url"])
    resume_after, futures = {}, {}
    with GoalExecutor() as executor:
        while True:
            with coordinator.lock:
                previous = len(coordinator.goals)
                discover_page_goals(coordinator)
                changed = len(coordinator.goals) != previous
                running = set(futures.values())
                now = monotonic()
                active = sum(goal["status"] in {"RUNNING", "DEFERRED"} for goal in coordinator.goals.values())
                for key, goal in coordinator.goals.items():
                    if key in running or goal["status"] in terminal_statuses or resume_after.get(key, 0) > now:
                        continue
                    if goal["status"] == "WAITING":
                        if active >= 64:
                            continue
                        active += 1
                    goal["status"] = "RUNNING"
                    futures[executor.submit(copy_context().run, run_source_page_goal, coordinator, key)] = key
                    changed = True
                if changed:
                    coordinator.save()
            coordinator.flush()
            if not futures:
                break
            done, _ = wait(futures, timeout=1, return_when=FIRST_COMPLETED)
            for future in done:
                key = futures.pop(future)
                delay = future.result()
                with coordinator.lock:
                    if coordinator.goals[key]["status"] == "DEFERRED":
                        resume_after[key] = monotonic() + (delay or 3)
    coordinator.flush(force=True)
    if any(goal["status"] not in terminal_statuses for goal in coordinator.goals.values()):
        raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
    merge_page_capture(coordinator, workspace, repository)
