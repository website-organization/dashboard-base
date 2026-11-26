from app.acceptance_contract import checks
from app.acceptance_report import acceptance_report, digest, finish_check


def verified_acceptance(review, publication):
    review["validated_release"] = publication
    review["validated_artifact"] = {"identity": publication, "files": {"index.html": "a" * 64}}
    report = acceptance_report(review)
    report["plan"] = {
        "complete": True,
        "checks": [{"id": name, "required": True} for name in checks],
        "identity": {
            "artifact": publication,
            "artifact_files": digest(review["validated_artifact"]["files"]),
            "original": digest(review.get("source", {})),
            "rebuild": digest(review.get("rebuild_plan")),
            "functions": digest(review.get("function_planning")),
        },
    }
    for name in checks:
        report = finish_check(report, name, "PASSED", publication)
    return report
