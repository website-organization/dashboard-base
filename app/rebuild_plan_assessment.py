from app.agent_assessment import assess_source_functions
from app.rebuild_asset_destinations import planning_asset_destinations
from app.rebuild_global_documents import planning_evidence_prompt
from app.rebuild_image_reading import read_original_image_words, slideshow_image_targets, validate_image_readings
from app.rebuild_plan_bound_schema import bound_rebuild_plan_schema
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_plan_instructions import rebuild_instructions
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_plan_visuals import validate_rebuild_visual_arguments
from app.rebuild_proposal_positions import expand_proposal_positions, index_proposal_positions
from app.rebuild_scope_policy import bound_scope_instructions
from app.rebuild_variant_sources import variant_comparison_regions
from app.source_media_layout import original_bitmap_regions
from app.source_navigation_title import navigation_restoration_hints


def assessment_image_words(context, images, original_readings):
    if original_readings is None:
        return read_original_image_words(context, images)
    return validate_image_readings({"readings": original_readings}, slideshow_image_targets(context))


def assess_rebuild_proposal(context, images=(), *, original_readings=None, evidence=None):
    validate_rebuild_visual_arguments(context, images)
    original, documents = planning_evidence_prompt(context) if evidence is None else evidence
    prompt = {
        "instructions": rebuild_instructions + bound_scope_instructions(context),
        "original": original,
        "previous_pipeline_findings": context.get("previous_pipeline_findings", []),
        **navigation_restoration_hints(context),
        **variant_comparison_regions(context),
        **planning_asset_destinations(context),
        **original_bitmap_regions(context, slideshow_image_targets(context)),
    }
    if images:
        banners = [
            asset["path"]
            for asset in context.get("prepared_materials", {}).get("media", [])
            if (asset.get("original_quality_assessment") or {}).get("kind") == "BANNER" and not asset.get("original_information_assessment")
        ]
        if banners:
            prompt.update(banners_to_inspect=banners, required_image_inspection=True)
            prompt["instructions"] += (
                " Prüfe die Originalbanner unter banners_to_inspect in den zugehörigen eigenen Bildansichten. "
                "Enthält ein Banner Besucherinformationen, gib alle lesbaren Überschriften, Namen und Leistungsangaben in der "
                "Originalsprache im Plan wieder. Benenne das konkrete HTML-Element, die Zieldatei und den Platz im Layout. "
                "Belege rein bildliche Inhalte an der Darstellung. Unlesbares als offen ausweisen."
            )
    if words := assessment_image_words(context, images, original_readings):
        prompt["independent_original_image_readings"] = words
        prompt["required_image_inspection"] = True
        prompt["instructions"] += (
            " Überprüfe den unabhängig gelesenen Wortlaut am zugeordneten Originalbild. Plane alle bestätigten Texte vollständig "
            "in der jeweiligen Medienentscheidung. Prüfe mehrdeutige oder senkrechte Schrift mit eigenen Ausschnitten."
        )
    schema = bound_rebuild_plan_schema(context)
    prompt, positions = index_proposal_positions(prompt, schema)
    assessment_options = {"optional_documents": documents} if documents else {}
    for attempt in range(2):
        response = candidate = None
        try:
            response = candidate = assess_source_functions(prompt, schema, images, **assessment_options)
            if positions:
                candidate = expand_proposal_positions(response, positions)
            return validate_rebuild_plan(candidate, context)["plan"]
        except ValueError as error:
            if attempt:
                raise InvalidRebuildAssessment(error, context, candidate, "PROPOSAL") from error
            prompt = {**prompt, "validation_feedback": {"message": str(error), "previous_response": response}}
    raise ValueError("Vollständiger konkreter Nachbauplan fehlt")
