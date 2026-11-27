from copy import deepcopy

from app.source_function_inventory import inventory_digest
from app.source_interaction_observations import validate_interaction_observation
from app.source_interaction_program import interaction_program_sha256
from app.source_interaction_resume import merged_interaction_observation


def update_interaction_resume(review, path, tree):
    state = review.get("update_interaction_capture", {})
    if state.get("source_tree") != tree or state.get("program_sha256") != interaction_program_sha256():
        return {}
    result = {}
    for width, observation in state.get("pages", {}).get(path, {}).items():
        if observation["omitted"]:
            raise ValueError("Update-Ausgangsbedienung benötigt eine Ergänzung außerhalb ihrer dokumentierten Erfassungsgrenzen")
        result[width] = {
            **{key: deepcopy(observation[key]) for key in ("continuation", "observed", "queued", "omitted")},
            "previous_sha256": inventory_digest(observation),
        }
    return result


def receive_update_interactions(progress, current, views):
    prior = progress.state.get("update_interaction_capture", {})
    compatible = prior.get("source_tree") == current["source_tree"] and prior.get("program_sha256") == interaction_program_sha256()
    pages = deepcopy(prior.get("pages", {})) if compatible else {}
    original = progress.state.get("update_source", progress.state["source"])["documents"][current["path"]]
    own = pages.setdefault(current["path"], {})
    for view in views:
        observation = validate_interaction_observation({"interactions": view.get("interactions"), "requests": []}, original)
        key = str(view["width"])
        own[key] = merged_interaction_observation(own.get(key), observation, [])
    state = {"source_tree": current["source_tree"], "pages": pages, "program_sha256": interaction_program_sha256()}
    source = {**progress.state.get("update_source", {}), "interaction_observations": pages}
    progress.save("UPDATE_INTERACTIONS", update_interaction_capture=state, update_source=source)
    return all(own.get(str(width), {}).get("complete") is True for width in (1440, 390))


def update_interactions_complete(review):
    source = review.get("update_source", {})
    state = review.get("update_interaction_capture", {})
    paths = source.get("documents", {})
    return (
        bool(paths)
        and state.get("source_tree") == review.get("update_reference_tree")
        and all(state.get("pages", {}).get(path, {}).get(str(width), {}).get("complete") is True for path in paths for width in (1440, 390))
    )
