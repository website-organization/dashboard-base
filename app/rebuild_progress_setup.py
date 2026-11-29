from datetime import UTC, datetime

from flask import current_app

from app.build_progress import check_job_lease
from app.database import database
from app.planning_progress_files import planning_progress_file
from app.rebuild_plan_order import required_rebuild_pages
from app.source_function_inventory import inventory_digest


def initialize_planning_progress(progress, contexts, state, components):
    number = progress.state["pipeline"]["round"]
    identity = inventory_digest(
        {key: state.get(key) for key in ["source_sha256", "original_audit_sha256", "materials_sha256", "projection_sha256", "planner_sha256"]}
    )
    descriptors = {}
    for index, page in enumerate(contexts.source["pages"]):
        path = contexts.routes[page["url"]]
        descriptors[str(index)] = {"key": str(index), "label": page.get("title") or path, "source_url": page["url"], "path": path}
    descriptors["global"] = {"key": "global", "label": "Gesamtplan", "source_url": None, "path": None}
    for key, entry in descriptors.items():
        try:
            entry["waiting_for"] = [str(value) for value in required_rebuild_pages(contexts, None if key == "global" else int(key))]
        except ValueError:
            entry["waiting_for"] = []
    check_job_lease(lock=True)
    with planning_progress_file(progress.build_id, number) as value:
        if value.get("identity") != identity:
            value["scopes"] = {}
        for key, entry in descriptors.items():
            previous = value["scopes"].get(key, {})
            value["scopes"][key] = {
                "status": "PENDING",
                "started_at": None,
                "finished_at": None,
                "model_calls": [],
                "reused": False,
                "error": None,
                "step": "Wartet auf vollständige Teilpläne" if key == "global" else "Offen",
                **previous,
                **entry,
            }
        value.update(
            identity=identity,
            total_pages=len(contexts.source["pages"]),
            parallelism=max(1, min(4, int(current_app.config.get("REBUILD_PLAN_WORKERS", 1)))),
            shared_files=[item["path"] for item in components],
            updated_at=datetime.now(UTC).isoformat(),
        )
    database.session.commit()
