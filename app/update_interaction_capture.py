from copy import deepcopy

from app.mock_browser_files import browser_directories
from app.source_function_cleanup import remove_function_request
from app.source_function_inventory import inventory_digest
from app.source_interaction_observations import validate_interaction_observation
from app.source_interaction_program import interaction_program_sha256
from app.source_interaction_resume import merged_interaction_observation


def refresh_update_capture(progress, tree):
    review = progress.state
    state = review.get("update_interaction_capture", {})
    current = review.get("update_reference_capture") or {}
    program = interaction_program_sha256()
    stale = bool(state) and (state.get("source_tree") != tree or state.get("program_sha256") != program)
    stale = stale or bool(current) and (current.get("source_tree") != tree or current.get("program_sha256") != program)
    stale = stale or bool(review.get("update_reference_views")) and not state
    if not stale:
        return
    if current:
        remove_function_request(browser_directories()[0], current["id"])
    source = {key: value for key, value in review.get("update_source", {}).items() if key not in {"rendered_documents", "interaction_observations"}}
    progress.save(
        "UPDATE_REFERENCES_STALE",
        update_source=source,
        update_interaction_capture={},
        update_reference_capture=None,
        update_reference_views={},
        update_reference_tree=None,
        update_reference_full_page=False,
        update_reference_failures={},
    )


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
    if current.get("program_sha256") != interaction_program_sha256():
        raise ValueError("Update-Ausgangsaufnahme gehört zu einem anderen Erfassungsprogramm")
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
        and state.get("program_sha256") == interaction_program_sha256()
        and state.get("source_tree") == review.get("update_reference_tree")
        and all(state.get("pages", {}).get(path, {}).get(str(width), {}).get("complete") is True for path in paths for width in (1440, 390))
    )
