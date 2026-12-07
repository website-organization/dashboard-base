import json

from app.admin_change_rules import admin_phase_instructions
from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest
from app.build_review_metadata import metadata_path
from app.phase_state_values import PhaseStateValues


def public_admin_phase(build, review, phase):
    state = review.get("admin_change", {})
    fields = {0: ("plan", "calls"), 2: ("goals",), 7: (), 4: ("inspection", "calls", "diff")}[phase]
    try:
        with artifact_manifest(build.id, create=False) as (directory, manifest):
            values = PhaseStateValues(directory, manifest)
            source = manifest.get("state", {}).get("fields", {})
            state = {key: metadata_path(values, source, ("admin_change", key)) for key in fields}
            rules = admin_phase_instructions(directory, phase) if phase != 4 else None
    except (FileNotFoundError, ArtifactOwnerMismatch):
        rules = None
    plan = state.get("plan") or {}
    goals = list((state.get("goals") or {}).values()) if phase == 2 else plan.get("goals", [])
    calls = (state.get("calls") or {}).get(str(phase), [])
    inspection = state.get("inspection") or {}
    result = {
        "summary": plan.get("summary"),
        "goals": goals,
        "calls": calls,
        "rules": rules,
        "answer": inspection.get("answer"),
        "missing": inspection.get("missing", []),
        "result": inspection.get("result"),
        "diff": (state.get("diff") or {}).get("patch"),
        "execution_errors": json.dumps(inspection.get("execution_errors", []), ensure_ascii=False),
    }
    return result
