from app.rebuild_image_reading import original_word_findings, slideshow_image_targets
from app.rebuild_plan_blockers import rebuild_review_blockers
from app.rebuild_review_delivery import only_incomplete_reading
from app.rebuild_word_normalization import missing_original_word_reason, original_word_subject


def missing_image_words(record):
    return {
        (item["subject"].removeprefix(original_word_subject), item["reason"].removeprefix(missing_original_word_reason))
        for item in (record.get("review") or {}).get("findings", [])
        if item["subject"].startswith(original_word_subject) and item["reason"].startswith(missing_original_word_reason)
    }


def has_new_review_evidence(record, context):
    previous = record.get("previous_attempts", [])
    if not isinstance(previous, (tuple, list)) or len(previous) != 1 or not isinstance(previous[0], dict) or previous[0].get("previous_attempts"):
        return False
    earlier = previous[0]
    review = record.get("review") or {}
    earlier_review = earlier.get("review") or {}
    if record.get("plan_sha256") == earlier.get("plan_sha256") and only_incomplete_reading(earlier_review):
        return any(finding["subject"] != earlier_review["findings"][0]["subject"] for finding in review.get("findings", []))
    criteria = ("coverage_complete", "information_preserved", "functions_feasible", "media_sharpness_evidenced", "improvement_explained")
    if (
        earlier_review.get("findings")
        and not earlier["plan"]["blockers"]
        and record["plan"]["blockers"]
        and record.get("plan_sha256") != earlier.get("plan_sha256")
        and review
        and not rebuild_review_blockers(review)
    ):
        return True
    if review.get("findings") and record.get("plan_sha256") != earlier.get("plan_sha256"):
        resolved = any(earlier_review.get(key) is False and review.get(key) is True for key in criteria)
        newly_failed = any(earlier_review.get(key) is True and review.get(key) is False for key in criteria)
        if resolved and newly_failed:
            return True
    additions = missing_image_words(record) - missing_image_words(previous[0])
    return bool(additions) and any(path in slideshow_image_targets(context) for path, _ in additions)


def previous_original_word_blockers(context, plan, previous):
    words = set()
    while previous:
        prior = previous[0]
        words.update(missing_image_words(prior))
        previous = prior.get("previous_attempts", [])
    if not words:
        return []
    targets = slideshow_image_targets(context)
    by_path = {}
    for path, word in sorted(words):
        if path in targets:
            by_path.setdefault(path, []).append(word)
    readings = [{"path": path, "texts": texts, "uncertain": False} for path, texts in by_path.items()]
    return original_word_findings(context, plan, readings)
