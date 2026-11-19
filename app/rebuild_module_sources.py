import hashlib

from app.agent_files import website_path, website_text


def prepared_module_sources(workspace, files):
    result = []
    for name, digest in files.items():
        if not name.endswith((".ts", ".tsx", ".html")):
            continue
        path = workspace.site / website_path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError("Nachbauplanung benötigt reguläre eigene vorbereitete Moduldateien")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("Vorbereiteter Modultext wurde seit seiner Erfassung verändert")
        text = content.decode("utf-8")
        website_text(text)
        result.append({"path": name, "sha256": digest, "content": text})
    return result
