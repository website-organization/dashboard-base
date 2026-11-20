from app.rebuild_plan_assessment import assess_rebuild_proposal, assess_rebuild_review
from app.rebuild_plan_blockers import rebuild_scope_blockers
from app.rebuild_plan_storage import rebuild_record, store_rebuild_record


def can_refine_rebuild_record(record, context):
    review = record.get("review")
    if record["status"] != "BLOCKED" or record.get("previous_attempts") or review is None:
        return False
    criteria = ["coverage_complete", "information_preserved", "functions_feasible", "media_sharpness_evidenced", "improvement_explained"]
    return all(review[key] is True for key in criteria) and review["uncertain"] is False and bool(rebuild_scope_blockers(record, context))


def refine_rebuild_record(progress, context, record, state, key, images):
    if can_refine_rebuild_record(record, context):
        progress.verify()
        plan = assess_rebuild_proposal(context, images, previous_attempt=record)
        record = rebuild_record(plan, context, previous_attempts=[record])
        state["pages"][key] = store_rebuild_record(progress, context, record)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
    if record.get("previous_attempts") and record["review"] is None:
        progress.verify()
        independent = assess_rebuild_review(context, record["plan"], images)
        record = rebuild_record(record["plan"], context, independent, record["previous_attempts"])
        state["pages"][key] = store_rebuild_record(progress, context, record)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
    return record
