import hashlib
import json

from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import phase_artifact_directory
from app.website_project_results import store_project_results

phase_fields = {
    1: (
        "source",
        "original_snapshot",
        "original_initial_snapshot",
        "original_resources",
        "original_audit",
        "original_dependencies",
        "original_catalogue",
        "original_image_information",
    ),
    2: ("rebuild_plan", "update_plan", "generation_strategy", "website_planning", "website_planning_findings"),
    3: ("response", "media_plan", "media_library", "validation_error", "generation_feedback"),
    4: ("function_planning",),
    5: ("acceptance", "source_functions", "presentation"),
    6: ("website_planning", "website_planning_findings"),
    7: ("website_planning", "website_planning_findings"),
    8: ("technical_cleanup", "response"),
}


def store_phase_artifacts(directory, manifest, state, encode=None):
    if state.get("independent_website"):
        manifest.update(workflow="independent", pipeline_policy=state["pipeline"]["policy"])
        if state["pipeline"].get("rounds"):
            store_project_results(directory, manifest, state, encode=encode)
        return
    pipeline = state.get("pipeline", {})
    number = pipeline.get("round", 1)
    phase = pipeline.get("phase", 0) + 1
    destination = phase_artifact_directory(directory, number, phase)
    manifest["round"] = number
    record = next((entry for entry in pipeline.get("rounds", []) if entry["number"] == number), {})
    path = destination / "ergebnis.json"
    result = json.loads(read_artifact_file(path)) if path.exists() else {}
    result.update({key: state[key] for key in phase_fields[phase] if key in state})
    origins = manifest.setdefault("field_origins", {})
    references = {}
    relative = path.relative_to(directory).as_posix()
    for key, value in state.items():
        if key in {"pipeline", "round_findings", "stage"}:
            continue
        digest = hashlib.sha256(json_artifact(value)).hexdigest()
        prior = origins.get(key, {})
        if prior.get("sha256") != digest:
            result[key] = value
            origins[key] = {"file": relative, "sha256": digest}
        elif prior.get("file") != relative:
            references[key] = prior
    result["inputs"] = references
    result.update(
        stage=state.get("stage"),
        progress=record.get("phases", {}).get(str(phase - 1)),
        findings=[entry for entry in state.get("round_findings", []) if entry["phase"] == phase - 1],
    )
    if phase == 4:
        result["acceptance_plan"] = state.get("acceptance", {}).get("plan")
        result["function_contracts"] = state.get("function_contracts")
    result["artifacts"] = {
        kind: list(records.values())
        for kind, records in manifest["records"].items()
        if (phase == 1 and kind in {"resources", "views", "catalogues"})
        or (phase == 2 and kind == "plans")
        or (phase == 5 and kind == "presentations")
    }
    content = json_artifact(result)
    if not path.exists() or read_artifact_file(path) != content:
        write_artifact_file(path, content)
    manifest.setdefault("phases", {}).setdefault(str(number), {})[str(phase)] = path.relative_to(directory).as_posix()
