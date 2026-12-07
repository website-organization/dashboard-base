import hashlib


def admin_implementation_inputs(progress, workspace, task):
    if progress.state["pipeline"]["policy"] != 8:
        return {"task": task}
    change = progress.state["admin_change"]
    design = change.get("design")
    if not design:
        raise ValueError("Umsetzung benötigt die verbindlichen Designvorgaben")
    bindings = {entry["id"]: entry for entry in progress.state.get("prepared_media_bindings", [])}
    media = []
    for identifier in task["media_ids"]:
        if identifier not in bindings:
            raise ValueError("Umsetzung benötigt vollständig freigegebene Medien: " + identifier)
        entry = bindings[identifier]
        path = workspace.site / entry["approved_path"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Vorbereitetes Medium fehlt oder wurde verändert: " + identifier)
        media.append(entry)
    return {"task": task, "design": design, "prepared_media": media}
