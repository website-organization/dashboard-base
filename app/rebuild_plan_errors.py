import hashlib
import json

from app.source_function_inventory import inventory_digest


class InvalidRebuildAssessment(ValueError):
    def __init__(self, error, context, candidate, phase):
        super().__init__(str(error))
        serialized = json.dumps(candidate, ensure_ascii=True, separators=(",", ":"))
        self.details = {
            "phase": phase,
            "page_index": context["page_index"],
            "source_sha256": context["source_sha256"],
            "input_sha256": inventory_digest(context),
            "candidate_sha256": hashlib.sha256(serialized.encode()).hexdigest(),
            "validation_error": str(error)[:4000],
            "candidate_json": serialized,
        }
