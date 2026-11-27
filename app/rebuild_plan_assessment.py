from flask import current_app, has_app_context

from app.agent_assessment import assess_source_functions
from app.rebuild_asset_destinations import planning_asset_destinations
from app.rebuild_delta_projection import compact_previous_findings
from app.rebuild_global_documents import planning_evidence_prompt
from app.rebuild_global_review import assess_global_rebuild_review
from app.rebuild_image_reading import original_word_findings, read_original_image_words, slideshow_image_targets, validate_image_readings
from app.rebuild_plan_blockers import incomplete_plan_endings, validate_rebuild_review
from app.rebuild_plan_bound_schema import bound_rebuild_plan_schema
from app.rebuild_plan_delta import apply_rebuild_delta, delta_instructions, previous_plan_prompt, rebuild_delta_schema
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_plan_instructions import rebuild_instructions, rebuild_review_instructions
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_plan_schema import rebuild_review_schema
from app.rebuild_plan_structural_review import structural_review_evidence
from app.rebuild_plan_visuals import validate_rebuild_visual_arguments
from app.rebuild_proposal_positions import expand_proposal_positions, index_proposal_positions
from app.rebuild_review_delivery import review_delivery_instructions
from app.rebuild_scope_policy import bound_scope_instructions
from app.rebuild_variant_sources import variant_comparison_regions
from app.source_media_layout import original_bitmap_regions
from app.source_navigation_title import navigation_restoration_hints


def assessment_image_words(context, images, original_readings):
    if original_readings is None:
        return read_original_image_words(context, images)
    return validate_image_readings({"readings": original_readings}, slideshow_image_targets(context))


def assess_rebuild_proposal(context, images=(), previous_attempt=None, *, original_readings=None, evidence=None):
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
    if images and previous_attempt is None:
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
    if previous_attempt is None and (words := assessment_image_words(context, images, original_readings)):
        prompt["independent_original_image_readings"] = words
        prompt["required_image_inspection"] = True
        prompt["instructions"] += (
            " Überprüfe den unabhängig gelesenen Wortlaut am zugeordneten Originalbild. Plane alle bestätigten Texte vollständig "
            "in der jeweiligen Medienentscheidung. Prüfe mehrdeutige oder senkrechte Schrift mit eigenen Ausschnitten."
        )
    if previous_attempt is not None:
        prompt["previous_attempt"] = previous_plan_prompt(previous_attempt, context)
        prompt["required_image_inspection"] = bool(images)
        prompt["revision_instructions"] = (
            "Überarbeite den vollständigen Vorschlag anhand seiner unabhängigen Prüfung. Prüfe jeden Widerspruch gegen Original und Code. "
            "Entferne nur nachweislich unbegründete Sperren; echte fehlende Funktionen und Unsicherheiten bleiben blockierend. "
            "Der vorherige Versuch bleibt vollständig erhalten. Der neue Vorschlag wird anschließend erneut unabhängig geprüft. "
        ) + delta_instructions
        if previous_attempt["plan"]["blockers"]:
            prompt["revision_instructions"] += (
                " Prüfe auch die Sperren im Vorschlag selbst anhand der zugehörigen Originalbelege und der jüngsten Prüfung. "
                "Benenne bei fortbestehenden Sperren den konkreten offenen Nachweis. Wenn alle nachweislich behoben sind, setze blockers auf []."
            )
    positions = ()
    if previous_attempt is None:
        schema = bound_rebuild_plan_schema(context)
        prompt, positions = index_proposal_positions(prompt, schema)
    else:
        schema = rebuild_delta_schema(context, previous_attempt)
    assessment_options = {"optional_documents": documents} if documents else {}
    for attempt in range(2):
        response = candidate = None
        try:
            response = candidate = assess_source_functions(prompt, schema, images, **assessment_options)
            if previous_attempt is not None:
                return apply_rebuild_delta(context, previous_attempt, candidate)
            if positions:
                candidate = expand_proposal_positions(response, positions)
            return validate_rebuild_plan(candidate, context)["plan"]
        except ValueError as error:
            if attempt:
                raise InvalidRebuildAssessment(error, context, candidate, "PROPOSAL") from error
            prompt = {**prompt, "validation_feedback": {"message": str(error), "previous_response": response}}
    raise ValueError("Vollständiger konkreter Nachbauplan fehlt")


def assess_rebuild_review(context, plan, images=(), *, original_readings=None, incomplete_reading=None):
    validate_rebuild_visual_arguments(context, images)
    if context.get("page_index") is None and context.get("archive_table_policy") == 1:
        return assess_global_rebuild_review(context, plan, assess_source_functions)
    readings = assessment_image_words(context, images, original_readings)
    original, documents = planning_evidence_prompt(context)
    delivery = compact_previous_findings({"plan": plan}, context["groups"])
    proposed_plan = delivery.pop("plan")
    if "plan_finding_row_format" in delivery:
        delivery["plan_finding_row_format"] = delivery["plan_finding_row_format"].replace("plan.findings", "proposed_plan.findings")
    prompt = {
        "instructions": rebuild_review_instructions + bound_scope_instructions(context) + review_delivery_instructions,
        "original": original,
        "proposed_plan": proposed_plan,
        **delivery,
        **navigation_restoration_hints(context),
        **variant_comparison_regions(context),
        **planning_asset_destinations(context),
        **original_bitmap_regions(context, slideshow_image_targets(context)),
        **({"previous_incomplete_reading": incomplete_reading} if incomplete_reading else {}),
        "required_image_inspection": bool(images),
        **({"independent_original_image_readings": readings} if readings else {}),
    }
    if has_app_context() and current_app.config.get("REBUILD_STRUCTURAL_REVIEW"):
        prompt.update(structural_review_evidence(context, plan, original))
    for attempt in range(2):
        candidate = None
        try:
            candidate = assess_source_functions(prompt, rebuild_review_schema(), images, **({"optional_documents": documents} if documents else {}))
            review = validate_rebuild_review(candidate)
            if findings := original_word_findings(context, plan, readings) + incomplete_plan_endings(plan):
                review = {**review, "information_preserved": False, "uncertain": True, "findings": [*review["findings"], *findings]}
            return review
        except ValueError as error:
            if attempt:
                raise InvalidRebuildAssessment(error, context, candidate, "REVIEW") from error
            prompt = {**prompt, "validation_feedback": {"message": str(error), "previous_response": candidate}}
    raise ValueError("Vollständige unabhängige Nachbauplanprüfung fehlt")
