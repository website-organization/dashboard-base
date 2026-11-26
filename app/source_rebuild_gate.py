from app.database import database
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.source_preservation import SourceFunctionUnavailable


def require_original_rebuild_plan(progress, materials=None):
    try:
        return validate_completed_rebuild_plan(progress.state, progress.build_id, materials)
    except (ValueError, TypeError, KeyError) as error:
        database.session.rollback()
        reason = "Nachbauplan fehlt oder ist technisch inkonsistent: " + str(error)
        progress.save("SOURCE_REVIEW", source_review=reason[:2000], source_review_step="rebuild_plan")
        raise SourceFunctionUnavailable(reason) from error
