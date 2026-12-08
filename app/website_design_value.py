from datetime import UTC, datetime

from app.function_plan_schema import strict_object
from app.pipeline_round_actions import record_round_action
from app.website_planning_schema import collection, text
from app.website_planning_state import planning_response, save_stage


def design_value_schema():
    return strict_object(
        {
            "usp": text,
            "improvements": collection(
                strict_object({"original_weakness": text, "improvement": text, "visitor_benefit": text, "application": text}), 1
            ),
            "image_positions": collection(
                strict_object(
                    {
                        "source_reference": text,
                        "placement": text,
                        "message": text,
                        "visitor_benefit": text,
                        "original_suitability": text,
                        "treatment": {"type": "string", "enum": ["PRESERVE", "IMPROVE", "REPLACE", "DISCARD"]},
                        "instruction": text,
                    }
                )
            ),
            "favicon": text,
            "information_distribution": text,
            "compact_footer": text,
        }
    )


def prepare_design_value(progress, instructions, context, images):
    stage = progress.state["website_planning"]["DESIGN"]
    if stage.get("value_assessment"):
        return stage["value_assessment"]
    started = stage.get("value_started_at") or datetime.now(UTC).isoformat()
    save_stage(progress, "DESIGN", stage, work_step="Original bewerten und Mehrwert festlegen", value_started_at=started)
    record_round_action(progress, 5, "design_value", "RUNNING")
    value = planning_response(
        progress,
        instructions
        + "\nErster Arbeitsschritt: Bewerte das Original und lege konkrete Verbesserungen und Bildpositionen fest. Noch kein Designplan.",
        design_value_schema(),
        context,
        image_documents=images,
    )
    record_round_action(progress, 5, "design_value", "COMPLETED")
    stage = progress.state["website_planning"]["DESIGN"]
    save_stage(
        progress,
        "DESIGN",
        stage,
        value_assessment=value,
        value_finished_at=datetime.now(UTC).isoformat(),
        work_step="Verbindlichen Designplan erstellen",
    )
    return value
