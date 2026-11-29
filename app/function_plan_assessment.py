from app.agent_assessment import assess_source_functions
from app.function_bound_schema import bound_function_plan_schema
from app.function_case_protocol import validate_function_plan
from app.rebuild_scope_progress import model_feedback, model_progress


def assessed_function_plan(prompt, inventory):
    for attempt in range(2):
        with model_progress(attempt):
            candidate = assess_source_functions(prompt, bound_function_plan_schema(inventory))
        try:
            return validate_function_plan(candidate, inventory)
        except ValueError as error:
            model_feedback(error)
            if attempt:
                raise
            prompt = {**prompt, "validation_feedback": {"message": str(error), "previous_response": candidate}}
    raise ValueError("Originalfunktions-Prüfprogramm wurde nicht vollständig erstellt")
