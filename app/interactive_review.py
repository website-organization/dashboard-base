import hashlib

from app.demo_preparation import active_demo_jobs, change_review_demo
from app.interactive_builds import admin_change_requests, completed_admin_changes, interactive_build
from app.interactive_definition import interactive_branches, interactive_control
from app.interactive_reply import observe_update_question, recover_interactive_update
from app.interactive_state import interactive_permission, interactive_transition, save_interactive_control
from app.mock_browser import run_browser_step
from app.mock_browser_failures import BrowserStepFailure
from app.mock_run_checks import publication_version, waiting
from app.mock_run_state import owned_run_site
from app.preview_approval import approve_preview
from app.preview_approval_state import latest_build, matches_approval, review_context
from app.preview_requirements import manual_checks
from app.website_publication import PublicationUnavailable


def inspect_interactive_build(case, updated=False):
    case, run, _, customer = owned_run_site(case.id)
    identifier = case.report["update_request_id"] if updated else max(admin_change_requests(case), default=0)
    if observe_update_question(case, identifier):
        return
    build = interactive_build(case, customer, updated)
    if build and build.status in {"SOURCE_REVIEW", "VALIDATION_FAILED", "WAITING_REPLY", "FAILED"}:
        raise ValueError("Die interaktive Website-Erstellung benötigt eine Fehlerprüfung")
    kind = "UPDATE" if build and build.update_request_id else "BUILD"
    payload = {"update_request_id": build.update_request_id} if kind == "UPDATE" else {"build_id": build.id} if build else {}
    waiting(build is not None and build.status == "PUSHED", kind, payload)
    completed = completed_admin_changes(case)
    if updated and build.update_request_id != case.report["update_request_id"]:
        case.report = {**case.report, "update_request_id": build.update_request_id}
    try:
        state, _, _, publication, _ = review_context(case.slug)
    except PublicationUnavailable:
        waiting(False, "PREVIEW", {"build_id": build.id})
    waiting(state["reason"] is None, "PREVIEW", {"build_id": build.id})
    version = publication_version(build.id, publication)
    try:
        proof = run_browser_step(case.id, "review", version)
    except BrowserStepFailure as error:
        if not updated:
            raise
        recover_interactive_update(case, build, version, error)
        return
    save_interactive_control(run, admin_changes=len(completed))
    interactive_transition(
        case,
        "UPDATED_REVIEW" if updated else "ADMIN_REVIEW",
        **{"updated" if updated else "initial": {"build_id": build.id, "publication": publication, "browser_task_id": proof["id"]}},
        completed_admin_builds=completed,
    )


def review_interactive_build(case, updated=False):
    case, run, _, customer = owned_run_site(case.id)
    if not updated and observe_update_question(case, max(admin_change_requests(case), default=0)):
        return
    completed_admin_changes(case)
    selected = case.report["updated" if updated else "initial"]
    build = latest_build(customer)
    if build is None:
        raise ValueError("Die eigene interaktive Demo wurde entfernt")
    if build.id != selected["build_id"] or active_demo_jobs(customer):
        interactive_transition(case, "UPDATED_BUILD" if updated else "INITIAL_BUILD")
        return
    _, _, _, publication, _ = review_context(case.slug)
    if matches_approval(build, publication):
        interactive_transition(case, "UPDATED_ACCEPT" if updated else "INITIAL_MAIL")
        return
    if not interactive_permission(case):
        return
    control = interactive_control(run.report)
    branch = interactive_branches[control["branch_index"]] if control["mode"] == "AUTOMATIC" else None
    if not updated and branch == "CHANGES" and control["admin_changes"] < 3:
        ordinal = control["admin_changes"] + 1
        key = hashlib.sha256(f"interactive-admin:{run.id}:{ordinal}".encode()).hexdigest()[:32]
        prompt = (
            f"Ergänze auf der Startseite einen zusätzlichen Absatz mit dem sichtbaren Satz: Interaktive Adminänderung {ordinal} {run.id[:6]}. "
            "Erhalte alle vorhandenen Inhalte, Bilder und Funktionen. Die zuvor ergänzten Absätze müssen unverändert sichtbar bleiben."
        )
        change_review_demo(customer, run.requested_by, build.id, prompt, key)
        return
    approve_preview(
        case.slug,
        {
            "build_id": build.id,
            "commit": publication["commit"],
            "sequence": publication["sequence"],
            "confirmed": True,
            "checks": dict.fromkeys(manual_checks, True),
        },
        run.requested_by,
    )
