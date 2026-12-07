import json

from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.phase_state_values import PhaseStateValues
from app.website_project_results import project_phases


def migrate_phase_files(directory, manifest, state):
    if not state.get("independent_website") or manifest.get("state", {}).get("policy") == 2:
        return
    logical = {position: phase for phase, position in project_phases.items()}
    paths = sorted([*directory.glob("schleife_*/phase_*/**/ergebnis.json"), *directory.glob("phase_*/**/ergebnis.json")])
    for path in paths:
        parts = path.relative_to(directory).parts
        number = int(parts[0].split("_")[1]) if parts[0].startswith("schleife_") else state["pipeline"]["round"]
        position = int(parts[1 if parts[0].startswith("schleife_") else 0].split("_")[1])
        if position not in logical:
            continue
        payload = json.loads(read_artifact_file(path, maximum=path.stat().st_size))
        current = {**state, "pipeline": {**state["pipeline"], "round": number, "phase": logical[position]}}
        codec = PhaseStateValues(directory, manifest, current)
        packed = {key: codec.pack(value) for key, value in payload.items()}
        write_artifact_file(path, json_artifact(packed))
