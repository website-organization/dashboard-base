from app.rebuild_plan_assessment import assess_rebuild_proposal, assess_rebuild_review
from app.rebuild_plan_blockers import rebuild_review_blockers, rebuild_scope_blockers
from app.rebuild_plan_storage import rebuild_record, store_rebuild_record
from app.rebuild_word_history import has_new_original_word_finding


def can_refine_rebuild_record(record, context):
    review = record.get("review")
    if record["status"] != "BLOCKED" or review is None:
        return False
    if record.get("previous_attempts") and not has_new_original_word_finding(record, context):
        return False
    review_blockers = rebuild_review_blockers(review)
    return bool(rebuild_scope_blockers(record, context) or review_blockers)


def refine_rebuild_record(progress, context, record, state, key, images):
    while True:
        if can_refine_rebuild_record(record, context):
            progress.verify()
            plan = assess_rebuild_proposal(context, images, previous_attempt=record)
            record = rebuild_record(plan, context, previous_attempts=[record])
            state["pages"][key] = store_rebuild_record(progress, context, record)
            progress.save("REBUILD_PLANNING", rebuild_plan=state)
        if not record.get("previous_attempts") or record["review"] is not None:
            return record
        progress.verify()
        independent = assess_rebuild_review(context, record["plan"], images)
        record = rebuild_record(record["plan"], context, independent, record["previous_attempts"])
        state["pages"][key] = store_rebuild_record(progress, context, record)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
