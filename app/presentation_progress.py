from datetime import UTC, datetime

from app.database import database


def presentation_progress(build, page, width, path, status, images, reason=None):
    review = build.review
    identity = review["function_execution"]["identity"]
    prior = review.get("presentation_review", {})
    state = dict(prior) if prior.get("identity") == identity else {"identity": identity, "pages": {}}
    key = f"{page['source_page']}:{width}:{path}"
    now = datetime.now(UTC).isoformat()
    previous = state["pages"].get(key, {})
    current = {
        "source_page": page["source_page"],
        "width": width,
        "path": path,
        "status": status,
        "images": images,
        "started_at": previous.get("started_at", now),
        "updated_at": now,
        "reason": reason,
    }
    state.update(pages={**state["pages"], key: current}, current=current)
    steps = dict(review.get("build_steps", {}))
    steps["browser_verification"] = {**steps.get("browser_verification", {}), "updated_at": now}
    build.review = {**review, "presentation_review": state, "build_steps": steps}
    database.session.commit()
