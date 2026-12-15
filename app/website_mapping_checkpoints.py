import hashlib
import json
from pathlib import Path

from app.build_artifact_files import json_artifact, write_artifact_file
from app.build_artifact_layout import build_artifact_directory, private_artifact_directory
from app.phase_state_files import PhaseStateFiles
from app.source_function_inventory import inventory_digest
from app.website_planning_finding_records import merge_planning_finding, planning_finding_record
from app.website_project_results import project_phase_directory


class MappingCheckpoints:
    def __init__(self, build_id, stage, policy):
        self.root = build_artifact_directory(build_id, create=False)
        self.scope = inventory_digest(
            {key: stage.get(key) for key in ("round", "input_sha256", "catalogue_sha256", "assignment_policy", "finding_policy", "batch_size")}
        )
        phase = project_phase_directory(self.root, stage["round"], 6, policy)
        self.directory = phase / "mappingpakete" / self.scope

    def store(self, key, result):
        content = json_artifact({"scope": self.scope, "batch": key, "result": result})
        digest = hashlib.sha256(content).hexdigest()
        private_artifact_directory(self.directory.parent)
        private_artifact_directory(self.directory)
        path = self.directory / (digest + ".body")
        if not path.exists():
            write_artifact_file(path, content)
        reference = {"file": path.relative_to(self.root).as_posix(), "sha256": digest, "bytes": len(content)}
        self.load(key, reference, [element["id"] for element in result["elements"]])
        return reference

    def load(self, key, reference, expected=None):
        if Path(reference["file"]).parent != self.directory.relative_to(self.root):
            raise ValueError("Mappingpaket gehört nicht zum aktuellen Planungsstand")
        value = json.loads(PhaseStateFiles(self.root, {}).read(reference))
        if value.get("scope") != self.scope or value.get("batch") != key:
            raise ValueError("Mappingpaket gehört nicht zum aktuellen Planungsstand")
        result = value["result"]
        identifiers = [element["id"] for element in result["elements"]]
        if len(identifiers) != len(set(identifiers)) or expected is not None and set(identifiers) != set(expected):
            raise ValueError("Gespeichertes Mappingpaket enthält nicht die beauftragten Originalpositionen")
        return result


def mapping_checkpoint_data(build_id, stage, policy):
    references = stage.get("batch_results", {})
    if not references or stage.get("status") == "COMPLETED":
        return stage.get("data", {})
    checkpoints = MappingCheckpoints(build_id, stage, policy)
    data = stage.get("data", {})
    elements, corrections = dict(data.get("elements", {})), list(data.get("corrections", []))
    findings = {entry["id"]: entry for entry in data.get("findings", [])}
    for key in stage.get("completed_batches", []):
        if key not in references:
            continue
        result = checkpoints.load(key, references[key])
        elements.update({element["id"]: element for element in result["elements"]})
        corrections.extend(result["corrections"])
        for finding in result["findings"]:
            entry = planning_finding_record(finding, stage["round"], "MAPPING")
            previous = findings.get(entry["id"])
            findings[entry["id"]] = merge_planning_finding(previous, entry) if previous else entry
    return {**data, "elements": elements, "corrections": corrections, "findings": list(findings.values())}
