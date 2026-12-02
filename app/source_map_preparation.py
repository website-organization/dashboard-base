import hashlib

from app.agent_files import AgentFileError
from app.prepared_text_cache import prepare_canonical_text
from app.rebuild_source_projection import planned_original_source
from app.source_catalog_preparation import write_catalog_modules
from app.source_http import SourceUnavailable
from app.source_map_bindings import map_binding_files
from app.source_preservation import SourceFunctionUnavailable
from app.source_umap_backup import prepare_missing_umap_backups


def prepare_map_bindings(progress, workspace, repository=None):
    try:
        backups = prepare_missing_umap_backups(progress)
        files, bindings = map_binding_files(planned_original_source(progress.state), progress.state.get("media_library", []), backups)
        if not files:
            return
        progress.verify()
        files = prepare_canonical_text(progress, workspace, files, repository)
        if progress.state.get("prepared_text_formatting"):
            bindings = [
                {
                    **entry,
                    "template_file_sha256": entry["file_sha256"],
                    "file_sha256": {name: hashlib.sha256(files[name].encode()).hexdigest() for name in entry["files"]},
                }
                for entry in bindings
            ]
        write_catalog_modules(workspace, files, bindings)
        if progress.state.get("map_bindings") != bindings:
            progress.save(progress.state["stage"], map_bindings=bindings)
    except (AgentFileError, SourceUnavailable, ValueError, KeyError, TypeError) as error:
        reason = "Originalkartenmodule benötigen eine Klärung: " + str(error)
        progress.save("SOURCE_REVIEW", source_review=reason[:2000], source_review_step="original_maps")
        raise SourceFunctionUnavailable(reason) from error
