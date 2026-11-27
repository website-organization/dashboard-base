from copy import deepcopy

from app.source_function_inventory import inventory_digest


def original_interaction_resume(progress, state, index):
    from app.source_audit_storage import original_audit_rows, stored_original_audit

    summary = state["pages"].get(str(index))
    if not summary or summary.get("interaction_complete") is True:
        return {}
    stored_original_audit(progress.build_id, state["source_sha256"], index, summary)
    result = {}
    for row in original_audit_rows(progress.build_id, state["source_sha256"], index):
        observation = row.proof["view"].get("interactions")
        if not observation or observation.get("resources_sha256") != state.get("resources_sha256"):
            continue
        if observation["omitted"]:
            raise ValueError(
                "Originalzustandserfassung benötigt eine Ergänzung außerhalb ihrer dokumentierten Grenzen: " + ", ".join(observation["limitations"])
            )
        result[str(row.width)] = {
            **{key: deepcopy(observation[key]) for key in ("continuation", "observed", "queued", "omitted")},
            "previous_sha256": inventory_digest(observation),
        }
    return result


def merged_interaction_observation(previous, observation, requests):
    if observation is None:
        return None
    digest = inventory_digest(requests)
    observation = {
        **observation,
        "request_batches": {digest: deepcopy(requests)},
        "states": [{**state, "requests_sha256": digest} for state in observation["states"]],
    }
    prior = observation.get("previous_sha256")
    if prior is not None:
        if not previous or prior != inventory_digest(previous):
            raise ValueError("Fortgesetzte Originalzustände gehören zu einem anderen gesicherten eigenen Erfassungsstand")
        return {
            **observation,
            "states": [*previous["states"], *observation["states"]],
            "request_batches": {**previous.get("request_batches", {}), **observation["request_batches"]},
        }
    return observation
