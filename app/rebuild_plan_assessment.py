from app.agent_assessment import assess_source_functions
from app.rebuild_global_documents import planning_evidence_prompt
from app.rebuild_plan_bound_schema import bound_rebuild_plan_schema
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_plan_instructions import rebuild_instructions
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_plan_visuals import validate_rebuild_visual_arguments
from app.rebuild_proposal_positions import expand_proposal_positions, index_proposal_positions
from app.rebuild_scope_policy import bound_scope_instructions
from app.rebuild_scope_progress import model_feedback, model_progress


def assess_rebuild_proposal(context, images=(), *, evidence=None):
    validate_rebuild_visual_arguments(context, images)
    original, documents = planning_evidence_prompt(context) if evidence is None else evidence
    prompt = {
        "instructions": rebuild_instructions + bound_scope_instructions(context),
        "original": original,
        "previous_pipeline_findings": context.get("previous_pipeline_findings", []),
    }
    schema = bound_rebuild_plan_schema(context)
    prompt, positions = index_proposal_positions(prompt, schema)
    assessment_options = {"optional_documents": documents} if documents else {}
    for attempt in range(2):
        response = candidate = None
        try:
            with model_progress(attempt):
                response = candidate = assess_source_functions(prompt, schema, images, **assessment_options)
            if positions:
                candidate = expand_proposal_positions(response, positions)
            return validate_rebuild_plan(candidate, context)["plan"]
        except ValueError as error:
            model_feedback(error)
            if attempt:
                raise InvalidRebuildAssessment(error, context, candidate, "PROPOSAL") from error
            prompt = {**prompt, "validation_feedback": {"message": str(error), "previous_response": response}}
    raise ValueError("Vollständiger konkreter Nachbauplan fehlt")
