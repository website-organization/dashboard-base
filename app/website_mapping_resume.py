from copy import deepcopy

from app.website_mapping_checkpoints import MappingCheckpoints
from app.website_mapping_policy import mapping_batch_size
from app.website_planning_state import save_stage


def resume_mapping_batches(progress, stage, items):
    checkpoints = MappingCheckpoints(progress.build_id, stage, progress.state["pipeline"].get("policy", 1))
    known = deepcopy(stage["data"].get("elements", {}))
    corrections, findings = list(stage["data"].get("corrections", [])), []
    completed, references = set(stage.get("completed_batches", [])), dict(stage.get("batch_results", {}))
    pending = []
    for index, start in enumerate(range(0, len(items), mapping_batch_size)):
        batch, key = items[start : start + mapping_batch_size], f"elements:{index}"
        if key not in completed:
            pending.append((index, batch))
            continue
        expected = [item["id"] for item in batch]
        if key not in references:
            if not all(identifier in known for identifier in expected):
                raise ValueError("Abgeschlossenes Mappingpaket enthält nicht alle Originalpositionen")
            result = {"elements": [known[identifier] for identifier in expected], "corrections": [], "findings": []}
            references[key] = checkpoints.store(key, result)
        result = checkpoints.load(key, references[key], expected)
        known.update({entry["id"]: entry for entry in result["elements"]})
        corrections.extend(result["corrections"])
        findings.extend(result["findings"])
    if stage["data"].get("elements"):
        stage = save_stage(progress, "MAPPING", stage, data={**stage["data"], "elements": {}}, batch_results=references)
    return checkpoints, stage, known, corrections, findings, completed, references, pending
