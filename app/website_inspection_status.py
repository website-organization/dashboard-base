from app.website_correction_schema import inspection_areas


def inspection_execution_status(areas):
    if set(areas) != set(inspection_areas):
        return "FAILED"
    complete = all(
        area.get("status") in {"PASSED", "FAILED", "NOT_CHECKABLE"} and not area.get("execution_errors") and not area.get("evaluation_incomplete")
        for area in areas.values()
    )
    return "COMPLETED" if complete else "FAILED"


def public_inspection_phase(phase, review, number):
    if review.get("pipeline", {}).get("policy") in {7, 8}:
        return phase
    if not review.get("independent_website") or not phase.get("finished_at"):
        return phase
    areas = review.get("phase_results", {}).get(str(number), {}).get("4", {}).get("areas", {})
    return {**phase, "status": inspection_execution_status(areas)}
