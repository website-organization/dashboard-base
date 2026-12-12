from copy import deepcopy
from datetime import UTC, datetime, timedelta
from secrets import token_hex

from app.pipeline_failure_types import external_failure, round_failures
from app.website_inspection_trace import inspection_update
from app.website_view_jobs import run_view_jobs, timestamp
from app.website_view_models import select_view_pages, summarize_views


def public_report(state):
    pages = []
    for page in state["pages"]:
        views = [{key: view[key] for key in ("width", "browser", "luna")} for view in page["views"]]
        pages.append({**page, "views": views})
    fields = ("started_at", "finished_at", "selection", "checking_started_at", "verdict", "error")
    return {key: state[key] for key in fields if key in state} | {"pages": pages}


def view_result(state, inherited):
    report = public_report(state)
    errors = [
        {"problem": step["error"], "evidence": f"{page['path']} · {view['width']} px · {name}"}
        for page in state["pages"]
        for view in page["views"]
        for name, step in (("Playwright", view["browser"]), ("Luna", view["luna"]))
        if step.get("error")
    ]
    if state.get("error"):
        errors.append({"problem": state["error"], "evidence": "Prüfung der Umsetzung"})
    verdict = state.get("verdict")
    findings = []
    if verdict == "Fehler gefunden":
        evidence = [
            f"{page['path']} ({view['width']} px): {view['luna']['text']}"
            for page in state["pages"]
            for view in page["views"]
            if view["luna"]["text"]
        ]
        findings.append({"id": state["id"], "status": "OPEN", "problem": verdict, "evidence": "\n".join(evidence)})
    return {
        "view_inspection": report,
        "status": "BLOCKED" if errors else "FAILED" if findings else "PASSED",
        "evidence": verdict or "Prüfung unvollständig",
        "findings": findings,
        "execution_errors": errors,
        "inherited_phase_errors": inherited,
    }


def inspect_website_views(progress, context, workspace, inherited):
    state = deepcopy(progress.state.get("iteration_browser") or {})
    if state.get("round") != context["round"] or state.get("planning_policy") != 4:
        state = {"round": context["round"], "planning_policy": 4, "started_at": timestamp(), "id": token_hex(16), "pages": []}
    if state.get("finished_at"):
        return view_result(state, inherited)

    def checkpoint():
        state["active"] = {
            view["id"]: view["expires_at"]
            for page in state["pages"]
            for view in page["views"]
            if not view["browser"].get("finished_at") and not state.get("finished_at")
        }
        progress.save("ITERATION_BROWSER", iteration_browser=deepcopy(state))
        inspection_update(view_inspection=public_report(state))

    def observe_selection(**values):
        state["selection"].update(values)
        if "request" in values:
            checkpoint()
        else:
            state["selection"]["finished_at"] = timestamp()

    if not state["pages"]:
        state["selection"] = {"started_at": timestamp()}
    checkpoint()
    try:
        if not state["pages"]:
            for page in select_view_pages(context, observe_selection):
                expires = (datetime.now(UTC) + timedelta(minutes=15)).isoformat()
                views = [
                    {"width": width, "path": page["path"], "id": token_hex(16), "expires_at": expires, "browser": {}, "luna": {}}
                    for width in (390, 1440)
                ]
                state["pages"].append({**page, "views": views})
            state["selection"].setdefault("finished_at", timestamp())
            state["checking_started_at"] = timestamp()
            checkpoint()
        run_view_jobs(progress, state, workspace.root.parent, checkpoint)
        if all("text" in view["luna"] for page in state["pages"] for view in page["views"]):
            state["verdict"] = summarize_views(state["pages"])
    except round_failures as error:
        if not state["pages"] and (selection := state.get("selection")):
            selection.setdefault("finished_at", timestamp())
            selection["error"] = str(error)
            if external_failure(error):
                checkpoint()
        if external_failure(error):
            raise
        state["error"] = str(error)
    state["finished_at"] = timestamp()
    checkpoint()
    return view_result(state, inherited)
