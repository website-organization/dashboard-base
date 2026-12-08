from app.admin_change_diff import admin_change_diff
from app.admin_change_trace import save_change
from app.assessment_context import phase_assessments
from app.function_plan_schema import strict_object
from app.website_planning_validation import validate_schema


def evaluation_schema():
    return strict_object(
        {
            "answer": {"type": "string", "enum": ["Ja", "Nein"]},
            "missing": {"type": "array", "items": {"type": "string", "minLength": 1}},
        }
    )


def inspect_admin_change(progress, workspace, assess):
    diff = admin_change_diff(progress, workspace)
    save_change(progress, diff=diff)
    prompt = {
        "admin_instruction": progress.brief["requested_changes"],
        "git_diff": diff["patch"],
        "question": (
            "Ist die Adminanweisung im anhand des Git-Diffs prüfbaren Umfang umgesetzt? Antworte mit Ja oder Nein. "
            "Bei Bild- und Medienaufträgen prüfe ausschließlich, ob die bisherige Bildreferenz durch die neue Datei ersetzt wurde "
            "und diese an den vorgesehenen Stellen eingebunden ist. Die neue Datei stammt aus der vorgelagerten Medienaufbereitung. "
            "Bewerte weder Bildinhalt, Schrift im Bild, Logos noch visuelle Qualität. Dafür ist hier kein Bildzugriff vorgesehen. "
            "Fehlender Bildzugriff und aus dem Diff nicht prüfbare visuelle Eigenschaften sind kein Mangel und kein Grund für Nein. "
            "Nenne unter missing ausschließlich konkrete, im Diff belegte fehlende oder falsche Umsetzungen. "
            "Ist der erforderliche Dateiaustausch einschließlich Einbindung erkennbar und fehlt sonst keine prüfbare Änderung, "
            "antworte Ja mit leerem missing. Behaupte keine durchgeführte Bildprüfung."
        ),
    }
    schema = evaluation_schema()
    with phase_assessments(None):
        evaluation = assess(progress, workspace, 4, prompt, schema)
    validate_schema(evaluation, schema)
    if (evaluation["answer"] == "Ja") != (not evaluation["missing"]):
        raise ValueError("Prüfantwort und Liste der nicht umgesetzten Änderungen widersprechen sich")
    findings = [
        {
            "id": f"admin-error-{index}",
            "status": "OPEN",
            "problem": missing,
            "evidence": "Bewertung anhand von Adminanweisung und Git-Diff",
            "expected": missing,
        }
        for index, missing in enumerate(evaluation["missing"], 1)
    ]
    result = {
        **evaluation,
        "mode": "DIFF",
        "findings": findings,
        "execution_errors": [],
        "result": evaluation["answer"] + (". Nicht umgesetzt: " + "; ".join(evaluation["missing"]) if findings else ". Alles umgesetzt."),
        "status": "FAILED" if findings else "PASSED",
        "execution_status": "COMPLETED",
    }
    save_change(progress, inspection=result)
    return result
