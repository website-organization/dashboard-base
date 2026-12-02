from copy import deepcopy
from datetime import UTC, datetime

from app.technical_cleanup_records import cleanup_actions


def invalidate_technical_cleanup(review, reason):
    cleanup = deepcopy(review.get("technical_cleanup", {}))
    release = cleanup.pop("release", None)
    if not release:
        return {}
    now = datetime.now(UTC).isoformat()
    cleanup.setdefault("releases", []).append({**release, "invalidated_at": now, "reason": reason})
    cleanup.update(reason=reason, updated_at=now)
    root = cleanup.get("nodes", {}).get("0:phase")
    if root:
        root.update(status="BLOCKED", reason=reason)
    pipeline = deepcopy(review["pipeline"])
    record = pipeline["rounds"][-1]["phases"].get("7") if cleanup.get("outer_round") == pipeline["round"] else None
    if record:
        record.update(status="BLOCKED", reason=reason, actions=cleanup_actions(cleanup))
    return {"technical_cleanup": cleanup, "pipeline": pipeline}
