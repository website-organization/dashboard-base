def catalogue_slider_states(catalogue, page, width, view):
    observation = view.get("slider")
    if observation is None:
        return
    for state in observation["states"]:
        origin = {"page": page, "collection": "rendered", "width": width, "field": "slider", "slider": state["slider"], "slide": state["slide"]}
        metadata = {
            **{key: value for key, value in observation.items() if key != "states"},
            **{key: value for key, value in state.items() if key != "media"},
        }
        identifier = catalogue.add("SLIDER_STATE", metadata, origin)
        for position, media in enumerate(state["media"]):
            catalogue.add("RENDERED_MEDIA", media, {**origin, "field": "media", "position": position, "state": identifier})
