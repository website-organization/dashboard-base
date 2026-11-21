def catalogue_catalog_states(catalogue, page, width, view):
    observation = view.get("catalog")
    if observation is None:
        return
    for state in observation["states"]:
        origin = {"page": page, "collection": "rendered", "width": width, "field": "catalog", "control": state["id"]}
        metadata = {
            "policy": observation["policy"],
            "script_sha256": observation["script_sha256"],
            "script_response_sha256": observation["script_response_sha256"],
            **{key: value for key, value in state.items() if key != "media"},
        }
        identifier = catalogue.add("CATALOG_VIEW", metadata, origin)
        for position, value in enumerate(state["media"]):
            catalogue.add("RENDERED_MEDIA", value, {**origin, "field": "media", "state": identifier, "position": position})
