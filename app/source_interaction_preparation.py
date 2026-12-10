from app.prepared_text_cache import prepare_canonical_text
from app.rebuild_source_projection import planned_original_source
from app.source_catalog_preparation import write_catalog_modules
from app.source_interaction_bindings import interaction_binding_files
from app.source_preservation import SourceFunctionUnavailable
from app.source_slider_data import slider_source_controls
from app.source_slider_evidence import original_slider_evidence


def prepare_interaction_bindings(progress, workspace, repository=None):
    try:
        observations = {
            index: original_slider_evidence(progress.state, progress.build_id, index)
            for index, page in enumerate(progress.state["source"]["pages"])
            if slider_source_controls(page) and progress.state.get("source_intent_policy") != 1
        }
        files, bindings = interaction_binding_files({**progress.state, "source": planned_original_source(progress.state)}, observations)
        if not files:
            return
        files = prepare_canonical_text(progress, workspace, files, repository)
        write_catalog_modules(workspace, files, bindings)
        if progress.state.get("interaction_bindings") != bindings:
            progress.save(progress.state["stage"], interaction_bindings=bindings)
    except (ValueError, KeyError, TypeError) as error:
        reason = "Originalnavigation oder Bilderfolge benötigt eine vollständige konkrete Übernahme: " + str(error)
        progress.save("SOURCE_REVIEW", source_review=reason[:2000], source_review_step="original_interactions")
        raise SourceFunctionUnavailable(reason) from error
