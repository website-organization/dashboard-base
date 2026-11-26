import hashlib

from app.source_function_scope import page_function_files as source_function_files


def page_function_files(workspace, path, bindings=(), artifact=None):
    files = source_function_files(workspace, path, bindings)
    if artifact is None:
        return files
    for entry in files:
        if not entry["path"].endswith(".html"):
            continue
        target = artifact["root"] / entry["path"]
        content = target.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if digest != artifact["files"].get(entry["path"]):
            raise ValueError("Funktionsprüfplan benötigt den unveränderten tatsächlich gebauten HTML-Stand")
        entry["built"] = {
            "sha256": digest,
            "release": artifact["identity"],
            "content": content.decode("utf-8"),
            "instruction": "Dies ist das tatsächlich gebaute HTML. Plane Selektoren und URLs anhand dieses Stands und der zugehörigen "
            "Skripte; Quellpfade können beim Build umgeschrieben worden sein. Prüfe auch erst nach Interaktionen erzeugte DOM-Zustände.",
        }
    return files
