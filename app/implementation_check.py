from app.rebuild_source_projection import planned_original_source
from app.source_routes import page_routes
from app.website_validation import SiteValidationError


def check_implementation(progress, workspace):
    paths = page_routes(planned_original_source(progress.state)).values()
    missing = [path for path in paths if not (workspace.site / path).is_file() or not (workspace.site / path).stat().st_size]
    if missing:
        raise SiteValidationError({"step": "implementation", "issues": [{"path": path, "code": "page-not-implemented"} for path in missing]})
    return {"implementation": "PASSED"}
