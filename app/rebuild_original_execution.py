from app.source_function_inventory import inventory_digest


def original_execution_metadata(proof):
    errors = proof["view"]["errors"]
    if not errors:
        return {}
    if not isinstance(errors, list) or any(not isinstance(value, str) or not value.startswith("ORIGINAL_") for value in errors):
        raise ValueError("Originalausführung benötigt tatsächlich gespeicherte Browserbefunde")
    return {
        "archive_execution": {
            "mode": "ARCHIVED_RESPONSE_BODIES",
            "proof_sha256": inventory_digest(proof),
            "errors": errors,
            "live_original_defect_confirmed": False,
            "limitations": ["ORIGINAL_RESPONSE_HEADERS_AND_SESSIONS_NOT_REPLAYED", "REPLAY_ERROR_IS_NOT_LIVE_ORIGINAL_PROOF"],
        }
    }
