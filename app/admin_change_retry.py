from copy import deepcopy


def restore_admin_retry(state, old, phase, positions):
    position = positions[phase]
    prior = old.get("admin_change", {})
    calls = {key: value for key, value in prior.get("calls", {}).items() if positions[int(key)] < position}
    state["admin_change"] = {"calls": deepcopy(calls)}
    for field, owner in (("design", 5), ("plan", 0), ("goals", 2)):
        if owner in positions and positions[owner] < position and field in prior:
            state["admin_change"][field] = deepcopy(prior[field])
    if 9 in positions and positions[9] < position:
        for field in ("media_preparation", "prepared_media_bindings"):
            if field in old:
                state[field] = deepcopy(old[field])
