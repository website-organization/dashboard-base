import hashlib
import json

from flask import current_app

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest, read_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.build_phase_artifacts import store_phase_artifacts
from app.job_compact_review import compact_job_review
from app.phase_state_migration import migrate_phase_files
from app.phase_state_values import PhaseStateValues

business_fields = {
    "stage",
    "commit_sha",
    "source_tree",
    "repository_source_tree",
    "expected_repository_tree",
    "pushed_at",
    "source_function_policy",
    "form_backend_id",
    "form_backend_source_build",
    "manual_approval",
    "independent_website",
    "admin_change_ready",
}


def build_state_summary(state):
    if state is None:
        return None
    summary = {name: state[name] for name in business_fields if name in state}
    summary["checks"] = {name: value for name, value in state.get("checks", {}).items() if isinstance(value, str)}
    functions = state.get("source_functions", {})
    planning = state.get("function_planning", {})
    summary["source_functions"] = {"status": functions.get("status")}
    summary["source_functions_verified"] = bool(
        functions.get("status") == "PASSED"
        and functions.get("source_tree") == state.get("source_tree")
        and functions.get("source_sha256")
        and functions["source_sha256"] == planning.get("source_sha256")
    )
    if state.get("independent_website"):
        from app.website_project_gate import project_workflow_error

        summary["source_functions_verified"] = project_workflow_error(state) is None
        pipeline = state.get("pipeline", {})
        current = state.get("iteration_browser", {}).get("current") or {}
        summary["iteration_inspection"] = {
            "round": pipeline.get("round"),
            "active": state.get("iteration_browser", {}).get("active", {}),
            "phase": pipeline.get("phase"),
            "status": pipeline.get("status"),
            "current": {name: current.get(name) for name in ("id", "expires_at")} if current else None,
        }
    if state.get("source", {}).get("source_url"):
        summary["source"] = {"source_url": state["source"]["source_url"]}
    if view := compact_job_review(state):
        summary["job_view"] = view
    return summary


def store_build_state(build_id, state, updated_fields=None):
    with artifact_manifest(build_id, write=True) as (directory, manifest):
        if state is None:
            manifest.pop("state", None)
        else:
            migrate_phase_files(directory, manifest, state)
            values = PhaseStateValues(directory, manifest, state)
            store_phase_artifacts(directory, manifest, state, encode=values.pack)
            previous = manifest.get("state", {})
            known = previous.get("fields", {}) if previous.get("policy") == 2 and updated_fields is not None else {}
            fields = {key: known[key] if key in known and key not in updated_fields else values.pack(value) for key, value in state.items()}
            manifest["state"] = {"policy": 2, "fields": fields}


def load_build_state(build_id, summary):
    if not current_app.config.get("WEBSITE_RUNNER_DIRECTORY"):
        return summary
    if not (build_artifact_directory(build_id, create=False) / "manifest.json").exists():
        return summary
    from app.website_phase_git_recovery import pending_git_restore

    if pending := pending_git_restore(build_id):
        return pending
    try:
        with artifact_manifest(build_id, create=False) as (directory, manifest):
            reference = manifest.get("state")
            if not reference:
                return summary
            if reference.get("policy") == 2:
                return PhaseStateValues(directory, manifest).unpack(reference["fields"])
            if reference["file"] not in {"state-a.json", "state-b.json"}:
                raise ValueError("Auftragszustand besitzt eine fremde Dateizuordnung")
            content = read_artifact_file(directory / reference["file"], maximum=reference["bytes"])
            if len(content) != reference["bytes"] or hashlib.sha256(content).hexdigest() != reference["sha256"]:
                raise ValueError("Auftragszustand widerspricht seinem Manifest")
            return json.loads(content)
    except (FileNotFoundError, ArtifactOwnerMismatch):
        return summary
