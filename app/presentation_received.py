import hashlib

from app.pipeline_check_collection import collect_check, require_no_findings
from app.presentation_context import presentation_paths
from app.presentation_proof import presentation_view
from app.presentation_target_assessment import assess_presentation_target


def presentation_identifier(identifier):
    return hashlib.sha256((identifier + ":presentation").encode()).hexdigest()[:32]


def attest_presentation_results(proof, current, build, page, checked_at, partial=False):
    paths = presentation_paths(build.review, page)
    if paths is None:
        return
    capture = {**current, "id": presentation_identifier(current["id"])}
    findings = []
    for view in proof["views"]:
        for target in view.get("presentation", []):
            own_paths = [target.get("path")]
            if own_paths[0] not in paths:
                findings.append({"path": page["path"], "code": "presentation-path-foreign"})
                continue
            clean = {key: value for key, value in target.items() if key != "review"}
            if (
                collect_check(
                    "presentation_structure", page["path"], lambda clean=clean, own_paths=own_paths: presentation_view([clean], own_paths), findings
                )
                is None
            ):
                continue
            collect_check(
                "presentation_assessment",
                own_paths[0],
                lambda view=view, target=target: assess_presentation_target(capture, build, page, checked_at, view, target, findings),
                findings,
            )
        missing = set(paths) - {target.get("path") for target in view.get("presentation", [])}
        findings.extend({"path": path, "code": "check-not-executable", "check": "presentation", "message": "Browserbild fehlt"} for path in missing)
    require_no_findings("browser", findings)
