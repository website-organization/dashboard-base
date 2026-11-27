from app.download_received import attest_download_results
from app.form_received import attest_form_results
from app.function_download_protocol import requested_function_downloads
from app.function_form_protocol import requested_function_forms
from app.function_tour_protocol import requested_function_tours
from app.panorama_received import attest_panorama_results
from app.pipeline_failure_types import external_failure, round_failures
from app.presentation_received import attest_presentation_results
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.website_validation import SiteValidationError


def collect_function_attestations(proof, current, build, plan, page, checked_at, partial=False):
    actions = []
    if requested_function_tours(plan, page):
        actions.append(("panoramas", lambda: attest_panorama_results(proof, current, build.id, plan, page, checked_at)))
    if requested_function_downloads(plan, page):
        actions.append(
            ("downloads", lambda: attest_download_results(proof, current, source_function_downloads(build.review, plan, page), checked_at))
        )
    if requested_function_forms(plan, page):
        actions.append(
            (
                "forms",
                lambda: attest_form_results(
                    proof,
                    current,
                    source_function_forms(build.review, plan, page),
                    build.review,
                    checked_at,
                    reused=build.review.get("function_execution", {}).get("reused_cases", {}).get(str(page["source_page"]), {}),
                ),
            )
        )
    actions.append(("presentation", lambda: attest_presentation_results(proof, current, build, page, checked_at, partial=partial)))
    findings = []
    for name, execute in actions:
        if partial and not any(view.get(name) for view in proof["views"]):
            findings.append({"path": page["path"], "code": "check-not-executable", "check": name, "message": "Browsernachweise fehlen"})
            continue
        try:
            execute()
        except SiteValidationError as error:
            findings.extend(error.feedback.get("issues", []))
        except round_failures as error:
            findings.append(
                {
                    "path": page["path"],
                    "code": "check-not-executable",
                    "check": name,
                    "message": str(error)[:2000],
                    "external": external_failure(error),
                }
            )
    return findings
