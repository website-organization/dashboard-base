from app.database import database
from app.models import WebsiteFormBackend
from app.source_function_inventory import inventory_digest
from app.source_interaction_program import interaction_program_sha256


def static_runtime_inputs(review, name):
    result = {}
    if name == "capture":
        result["capture_program"] = interaction_program_sha256()
    if name in {"capture", "planning", "content"}:
        identifier = review.get("form_backend_id")
        backend = database.session.get(WebsiteFormBackend, identifier) if type(identifier) is int else None
        result["form_backend_snapshot"] = (
            {
                "build_id": backend.build_id,
                "enabled": backend.enabled,
                "version": backend.version,
                "source_sha256": backend.source_sha256,
                "contracts_sha256": inventory_digest(backend.contracts),
            }
            if backend is not None
            else None
        )
    return result
