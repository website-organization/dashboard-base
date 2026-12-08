from pathlib import PurePosixPath

from app.agent_files import website_path


def media_change_schema():
    text = {"type": "string", "minLength": 1}
    return {
        "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{0,63}$"},
        "title": text,
        "prompt": text,
        "source": {"type": ["string", "null"]},
        "references": {"type": "array", "items": text},
        "target": text,
        "format": {"type": "string", "enum": ["PNG", "JPEG", "WEBP"]},
        "aspect_ratio": {"type": "string", "pattern": "^[1-9][0-9]{0,3}:[1-9][0-9]{0,3}$"},
        "acceptance": {"type": "array", "minItems": 1, "items": text},
    }


def validate_change_media(plan, workspace=None):
    media = plan["media_goals"]
    identifiers = {entry["id"] for entry in media}
    targets = {entry["target"] for entry in media}
    if len(identifiers) != len(media) or len(targets) != len(media):
        raise ValueError("Medienaufträge benötigen eindeutige Kennungen und Zieldateien")
    existing = workspace.inventory() if workspace is not None else None
    extensions = {"PNG": {".png"}, "JPEG": {".jpg", ".jpeg"}, "WEBP": {".webp"}}
    for task in media:
        website_path(task["target"], media=True)
        if PurePosixPath(task["target"]).suffix.lower() not in extensions[task["format"]]:
            raise ValueError("Medienformat und Zieldateiendung widersprechen sich")
        if task["source"] is not None:
            website_path(task["source"], media=True)
            if PurePosixPath(task["source"]).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg", ".svgz", ".ico"}:
                raise ValueError("Medienaufbereitung benötigt ein lokales Bild als Original")
            if task["source"] == task["target"] or task["source"] in targets:
                raise ValueError("Medienoriginale müssen erhalten bleiben und dürfen keine Zielvarianten anderer Aufträge sein")
            if existing is not None and task["source"] not in existing:
                raise ValueError("Medienauftrag verweist auf ein fehlendes Original")
        references = task.get("references", [])
        if len(set(references)) != len(references):
            raise ValueError("Medienreferenzen müssen eindeutig sein")
        for reference in references:
            website_path(reference, media=True)
            if PurePosixPath(reference).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg", ".svgz", ".ico"}:
                raise ValueError("Medienreferenz benötigt eine lokale Bilddatei")
            if reference in targets or existing is not None and reference not in existing:
                raise ValueError("Medienreferenz fehlt oder verweist auf eine Zieldatei")
        if existing is not None and task["target"] in existing:
            raise ValueError("Medienaufträge benötigen neue Zieldateien; vorhandene Medien bleiben erhalten")
    used = set()
    for goal in plan["goals"]:
        if len(set(goal["media_ids"])) != len(goal["media_ids"]) or not set(goal["media_ids"]) <= identifiers:
            raise ValueError("Umsetzungs-Goal verweist auf doppelte oder unbekannte Medienaufträge")
        used.update(goal["media_ids"])
        for path in goal["files"]:
            website_path(path)
            if path in targets:
                raise ValueError("Umsetzung darf keine vorbereiteten Medien bearbeiten")
    if used != identifiers:
        raise ValueError("Jeder Medienauftrag muss einem Umsetzungs-Goal zugeordnet sein")
