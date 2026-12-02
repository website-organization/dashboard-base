from app.function_plan_schema import strict_object
from app.website_planning_schema import collection, correction_schema, finding_schema, text


def function_assignment_schema(identifiers):
    return strict_object(
        {
            "functions": collection(strict_object({"id": {"type": "string", "enum": identifiers}, "reason": text})),
            "findings": collection(finding_schema()),
            "corrections": correction_schema(),
        }
    )


def function_disposition_schema(identifiers):
    return strict_object(
        {
            "dispositions": collection(
                strict_object(
                    {
                        "id": {"type": "string", "enum": identifiers},
                        "decision": {"type": "string", "enum": ["SUPPORT_ONLY", "UNNECESSARY", "UNRESOLVED"]},
                        "reason": text,
                    }
                )
            ),
            "findings": collection(finding_schema()),
            "corrections": correction_schema(),
        }
    )
