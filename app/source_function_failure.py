from app.acceptance_preview import record_preview_check
from app.source_function_cleanup import remove_function_request
from app.source_function_execution_state import save_function_execution
from app.website_validation import SiteValidationError


def failed_function_execution(build, execution, current, path, message, requests, repairable=False):
    remove_function_request(requests, current["id"])
    execution["current"] = None
    execution["last_failure"] = {"path": path, "message": str(message)[:2000]}
    if not hasattr(message, "feedback"):
        message = SiteValidationError(
            {
                "step": "browser",
                "issues": [
                    {"path": path, "code": "check-not-executable", "message": str(message)[:4000]},
                ],
            }
        )
    if message:
        execution.setdefault("failures", {})[str(current["page_index"])] = {
            "path": path,
            "code": "browser-failed",
            "message": str(message)[:4000],
            "request_id": current["id"],
            "issues": message.feedback["issues"],
        }
    save_function_execution(build, execution)
    publication = {key: execution["identity"][key] for key in ("commit", "sequence", "source_tree")}
    record_preview_check(build, "browser", publication, "RUNNING", {"pages": list(execution["pages"])}, list(execution["failures"].values()))
