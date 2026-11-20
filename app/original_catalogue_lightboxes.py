def catalogue_lightbox_states(catalogue, page, width, view):
    observation = view.get("lightbox")
    if observation is None:
        return
    for state in observation["states"]:
        origin = {"page": page, "collection": "rendered", "width": width, "field": "lightbox", "control": state["control"]}
        metadata = {
            **{key: value for key, value in observation.items() if key != "states"},
            **{key: value for key, value in state.items() if key != "media"},
        }
        identifier = catalogue.add("LIGHTBOX_STATE", metadata, origin)
        catalogue.add("RENDERED_MEDIA", state["media"], {**origin, "field": "media", "state": identifier})
