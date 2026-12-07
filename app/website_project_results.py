import json
from copy import deepcopy

from app.build_artifact_files import json_artifact, write_artifact_file
from app.build_artifact_layout import private_artifact_directory

project_phases = {0: 1, 5: 2, 6: 3, 9: 4, 2: 5, 7: 6, 4: 7, 8: 8}


def project_phase_number(phase, policy):
    if policy == 8:
        return {5: 1, 0: 2, 9: 3, 2: 4, 7: 5, 4: 6}[phase]
    return {0: 1, 2: 2, 7: 3, 4: 4}[phase] if policy == 7 else project_phases[phase]


def project_phase_directory(directory, number, phase, policy=None):
    if policy is None:
        path = directory / "manifest.json"
        manifest = json.loads(path.read_text()) if path.exists() else {}
        policy = manifest.get("pipeline_policy", 5)
    iteration = directory if policy >= 5 else private_artifact_directory(directory / ("schleife_" + str(number)))
    if policy == 8:
        label = {5: "design", 0: "planung", 9: "medienaufbereitung", 2: "umsetzung", 7: "technische_pruefung", 4: "pruefung"}[phase]
        return private_artifact_directory(iteration / f"phase_{project_phase_number(phase, policy)}_{label}")
    if policy == 7:
        name = {0: "phase_1_planung", 2: "phase_2_umsetzung", 7: "phase_3_technische_bereinigung", 4: "phase_4_pruefung"}[phase]
        return private_artifact_directory(iteration / name)
    return private_artifact_directory(iteration / ("phase_" + str(project_phases[phase])))


def public_result(value):
    if isinstance(value, dict):
        return {key: public_result(entry) for key, entry in value.items() if key not in {"lease_token", "owner", "owner_job_id"}}
    if isinstance(value, list):
        return [public_result(entry) for entry in value]
    return value


def store_project_results(directory, manifest, state, encode=None):
    manifest["workflow"] = "independent"
    pipeline = state["pipeline"]
    manifest["pipeline_policy"] = pipeline["policy"]
    number, phase = pipeline["round"], pipeline["phase"]
    current = pipeline["rounds"][-1]
    manifest["round"] = number
    if current["number"] != number:
        return
    destination = project_phase_directory(directory, number, phase, pipeline["policy"])
    phase_state = deepcopy(current["phases"][str(phase)])
    result = state.get("phase_results", {}).get(str(number), {}).get(str(phase), {})
    position = project_phase_number(phase, pipeline["policy"])
    payload = {"phase": position, "round": number, **phase_state, "result": public_result(result)}
    if encode:
        payload = {key: encode(value) for key, value in payload.items()}
    write_artifact_file(destination / "ergebnis.json", json_artifact(payload))
    reference = (destination / "ergebnis.json").relative_to(directory).as_posix()
    manifest.setdefault("phases", {}).setdefault(str(number), {})[str(position)] = reference
    cleanup = state.get("technical_cleanup", {})
    if phase == 7 and cleanup.get("outer_round") == number:
        store_project_subloops(destination, cleanup, encode=encode)


def store_project_subloops(destination, state, encode=None):
    for number in range(1, state.get("run", 0) + 1):
        iteration = private_artifact_directory(destination / ("subschleife_" + str(number)))
        for key, name in (("check", "pruefung"), ("correct", "korrektur")):
            path = private_artifact_directory(iteration / name)
            prefix = str(number) + ":" + key
            node = state.get("nodes", {}).get(prefix)
            if node is None:
                continue
            children = {name[len(prefix) + 1 :]: entry for name, entry in state["nodes"].items() if name.startswith(prefix + ":")}
            payload = {**public_result(node), "results": public_result(children)}
            if encode:
                payload = {key: encode(value) for key, value in payload.items()}
            write_artifact_file(path / "ergebnis.json", json_artifact(payload))
