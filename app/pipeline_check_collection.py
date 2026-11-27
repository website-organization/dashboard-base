from app.pipeline_failure_types import external_failure, round_failures
from app.website_validation import SiteValidationError


def collect_check(name, path, action, issues):
    try:
        return action()
    except SiteValidationError as error:
        issues.extend(error.feedback.get("issues", []))
    except round_failures as error:
        issues.append(
            {"path": path, "code": "check-not-executable", "check": name, "message": str(error)[:4000], "external": external_failure(error)}
        )
    return None


def require_no_findings(name, issues):
    if issues:
        raise SiteValidationError({"step": name, "issues": issues})
