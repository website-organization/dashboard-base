from app.acceptance_contract import acceptance_ready
from app.acceptance_gate import acceptance_gate_error
from app.acceptance_report import acceptance_report, digest, finish_check, prepare_check
from app.build_progress import check_job_lease
from app.build_website_artifacts import finalize_website_artifact
from app.database import database
from app.models import WebsiteAsset
from app.website_pipeline_state import complete_pipeline


def record_preview_check(build, name, publication, status, details=None, issues=None):
    if "pipeline" not in (build.review or {}) or "acceptance" not in build.review:
        return
    check_job_lease(lock=True)
    report, _ = prepare_check(build.review, name, digest(publication))
    evidence = {**(publication or {}), "details": details}
    feedback = {"step": name, "issues": issues or [{"path": "Website", "code": name + "-failed", "message": str(details)[:4000]}]}
    report = finish_check(report, name, status, evidence, feedback if status == "FAILED" or issues else None)
    build.review = {**build.review, "acceptance": report}
    database.session.commit()


def finish_acceptance(build, publication):
    if "pipeline" not in build.review or not acceptance_ready(build.review) or acceptance_gate_error(build, publication):
        return False
    check_job_lease(lock=True)
    finalize_website_artifact(build, publication)
    build.review = {**build.review, "pipeline": complete_pipeline(build.review), "acceptance": acceptance_report(build.review)}
    for asset in database.session.query(WebsiteAsset).filter_by(build_id=build.id):
        asset.content = None
    database.session.commit()
    return True
