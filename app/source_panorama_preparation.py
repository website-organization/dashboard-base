import hashlib

from app.agent_files import AgentFileError, website_text
from app.generation_invalidation import invalidate_prepared_generation
from app.source_panorama_bindings import panorama_binding_files
from app.website_limits import maximum_website_bytes, maximum_website_files


def prepare_panorama_bindings(progress, workspace):
    library = progress.state.get("media_library", [])
    files, bindings = panorama_binding_files(progress.state["source"], library)
    if not files:
        return
    current = workspace.inventory()
    required = {
        url for page in progress.state["source"]["pages"] for tour in page.get("panoramas", []) for scene in tour["scenes"] for url in scene["faces"]
    }
    media = {url: entry for entry in library for url in [entry["url"], *entry.get("source_urls", [])]}
    for url in required:
        entry = media[url]
        path = workspace.site / entry["path"]
        if entry["path"] not in current:
            raise AgentFileError("Vorbereitetes Rundgangsmodul benötigt unveränderte vorhandene Originalbilder")
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != entry["sha256"]:
                raise AgentFileError("Vorbereitetes Rundgangsmodul benötigt unveränderte vorhandene Originalbilder")
    replacements = {name: website_text(content) for name, content in files.items()}
    prospective = {**current, **{name: len(content) for name, content in replacements.items()}}
    if len(prospective) > maximum_website_files or sum(prospective.values()) > maximum_website_bytes:
        raise AgentFileError("Vorbereitete Rundgangsmodule überschreiten die Website-Grenzen")
    if any(
        parent.as_posix() in prospective
        for name in prospective
        for parent in (workspace.site / name).relative_to(workspace.site).parents
        if parent.as_posix() != "."
    ):
        raise AgentFileError("Vorbereitete Rundgangsmodule widersprechen vorhandenen Dateipfaden")
    if any((workspace.site / name).is_dir() for name in replacements):
        raise AgentFileError("Vorbereitete Rundgangsmodule dürfen kein Verzeichnis ersetzen")
    for name, content in replacements.items():
        if name in current and (workspace.site / name).read_bytes() == content:
            continue
        target = workspace.site / name
        target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        target.write_bytes(content)
        target.chmod(0o600)
    if progress.state.get("panorama_bindings") != bindings:
        invalidate_prepared_generation(progress)
        progress.save(progress.state["stage"], panorama_bindings=bindings)
