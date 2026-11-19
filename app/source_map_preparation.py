from app.agent_files import AgentFileError
from app.source_catalog_preparation import write_catalog_modules
from app.source_map_bindings import map_binding_files
from app.source_preservation import SourceFunctionUnavailable


def prepare_map_bindings(progress, workspace):
    try:
        files, bindings = map_binding_files(progress.state["source"], progress.state.get("media_library", []))
        if not files:
            return
        progress.verify()
        write_catalog_modules(workspace, files, bindings)
        if progress.state.get("map_bindings") != bindings:
            progress.save(progress.state["stage"], map_bindings=bindings)
    except (AgentFileError, ValueError, KeyError, TypeError) as error:
        reason = "Originalkartenmodule benötigen eine Klärung: " + str(error)
        progress.save("SOURCE_REVIEW", source_review=reason[:2000], source_review_step="original_maps")
        raise SourceFunctionUnavailable(reason) from error
