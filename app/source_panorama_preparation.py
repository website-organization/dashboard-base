import hashlib
import re

from app.agent_files import AgentFileError, website_text
from app.generation_invalidation import invalidate_prepared_generation
from app.original_catalogue_storage import load_original_catalogue
from app.prepared_text_cache import prepare_canonical_text
from app.rebuild_source_projection import planned_original_source
from app.source_panorama_bindings import panorama_binding_files
from app.source_panorama_static import panorama_copyrights
from app.source_preservation import SourceFunctionUnavailable
from app.website_limits import maximum_website_bytes, maximum_website_files, website_inventory_bytes


def prepare_panorama_bindings(progress, workspace, repository=None):
    if not any(page.get("panoramas") for page in progress.state["source"]["pages"]):
        return
    library = progress.state.get("media_library", [])
    try:
        static = (
            panorama_copyrights(progress.state["source"], load_original_catalogue(progress.state, progress.build_id))
            if progress.state.get("original_catalogue")
            else None
        )
        files, bindings = panorama_binding_files(planned_original_source(progress.state), library, static["pages"] if static else None)
    except ValueError as error:
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="original_functions")
        raise SourceFunctionUnavailable("Original-Rundgang benötigt eine Klärung: " + str(error)) from error
    if not files:
        return
    files = prepare_canonical_text(progress, workspace, files, repository)
    current = workspace.inventory()
    active = {entry["module"].rsplit("/", 1)[0] for entry in bindings}
    obsolete = set()
    for prior in progress.state.get("panorama_bindings", []):
        prefix = prior["module"].rsplit("/", 1)[0]
        if prefix in active:
            continue
        if not re.fullmatch(r"source-panorama-[a-f0-9]{16}", prefix) or prefix != "source-panorama-" + prior["source_sha256"][:16]:
            raise AgentFileError("Veraltete Rundgangsdaten gehören nicht zum eigenen generierten Bereich")
        obsolete.update(
            name
            for name in current
            if name.startswith(prefix + "/") and re.fullmatch(r"(?:tour|scene-[0-9]+)\.ts|information\.html", name[len(prefix) + 1 :])
        )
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
    prospective = {
        **{name: size for name, size in current.items() if name not in obsolete},
        **{name: len(content) for name, content in replacements.items()},
    }
    if len(prospective) > maximum_website_files or website_inventory_bytes(prospective) > maximum_website_bytes:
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
    for name in obsolete:
        (workspace.site / name).unlink()
    if progress.state.get("panorama_bindings") != bindings or static and progress.state.get("panorama_static_information") != static:
        invalidate_prepared_generation(progress)
        progress.save(progress.state["stage"], panorama_bindings=bindings, **({"panorama_static_information": static} if static else {}))
