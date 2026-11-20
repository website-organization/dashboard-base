def catalogue_lightbox_states(catalogue, page, width, view):
    observation = view.get("lightbox")
    if observation is None:
        return
    for state in observation["states"]:
        origin = {"page": page, "collection": "rendered", "width": width, "field": "lightbox", "control": state["control"]}
        metadata = {
            **{key: value for key, value in observation.items() if key not in {"states", "unavailable"}},
            **{key: value for key, value in state.items() if key != "media"},
        }
        identifier = catalogue.add("LIGHTBOX_STATE", metadata, origin)
        catalogue.add("RENDERED_MEDIA", state["media"], {**origin, "field": "media", "state": identifier})
    for unavailable in observation.get("unavailable", []):
        catalogue.add(
            "LIGHTBOX_UNAVAILABLE",
            unavailable,
            {"page": page, "collection": "rendered", "width": width, "field": "lightbox", "control": unavailable["control"]},
        )
