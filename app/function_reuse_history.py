import hashlib
import json
from pathlib import PurePosixPath

from flask import g

from app.build_artifact_files import json_artifact, read_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.phase_state_values import PhaseStateValues


def snapshot_field(root, document, name, visited=()):
    if document in visited or len(visited) >= 16:
        raise ValueError("Zyklischer historischer Eingabeverweis")
    path = PurePosixPath(document)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Historischer Eingabeverweis verlässt den Auftrag")
    documents = g.setdefault("function_reuse_documents", {})
    key = str(root), document
    if key not in documents:
        documents[key] = PhaseStateValues(root, {}).unpack(json.loads(read_artifact_file(root / document)))
    value = documents[key]
    reference = value.get("inputs", {}).get(name)
    if reference:
        result = snapshot_field(root, reference["file"], name, (*visited, document))
        if hashlib.sha256(json_artifact(result)).hexdigest() != reference["sha256"]:
            raise ValueError("Historischer Eingabewert wurde verändert")
        return result
    if name not in value:
        raise KeyError(name)
    return value[name]


def previous_function_review(build_id, review):
    number = review.get("pipeline", {}).get("round", 1) - 1
    if number < 1:
        return {}
    cache = g.setdefault("function_reuse_history", {})
    key = build_id, number
    if key in cache:
        return cache[key]
    root = build_artifact_directory(build_id, create=False)
    result = {}
    fields = {
        "source",
        "rebuild_plan",
        "update_plan",
        "original_audit",
        "response",
        "generated_page_ownership",
        "media_library",
        "source_downloads",
        "function_planning",
        "function_planning_corrections",
        "function_contracts",
        "function_execution",
        "validated_artifact",
        "artifact_dependencies",
        "catalog_bindings",
        "map_bindings",
        "interaction_bindings",
        "update_source",
        "update_interaction_capture",
        "form_backend_id",
        "form_backend_snapshot",
    }
    for name in fields:
        for phase in (5, 4, 3, 2, 1):
            try:
                result[name] = snapshot_field(root, f"schleife_{number}/phase_{phase}/ergebnis.json", name)
                break
            except (FileNotFoundError, KeyError, ValueError, OSError):
                continue
    cache[key] = result
    return result
