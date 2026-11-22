import json

from app.source_model_labels import model_name_in, model_prints_to_check


def model_identification_blockers(plan, context):
    evidence = context.get("linked_model_viewers", [])
    decisions = json.dumps(plan, ensure_ascii=False) if evidence else ""
    blockers = []
    for viewer in evidence:
        names = model_prints_to_check(viewer.get("printed_identification", {}))
        expected = viewer.get("model_information", {}).get("name")
        if not names or not expected:
            continue
        if not context.get("visible_model_marking_policy"):
            if any(not model_name_in(decisions, name) for name in [expected, *names]):
                blockers.append(
                    {
                        "subject": viewer["url"],
                        "reason": f"Die Originalansicht für {expected} trägt abweichende Modellbezeichnungen: {', '.join(names)}.",
                        "next_action": (
                            "Abweichende Aufdrucke im Nachbauplan benennen und einen sachlich zutreffenden Hinweis für Besucher festlegen."
                        ),
                    }
                )
            continue
        readings = viewer.get("visible_model_markings", {})
        labels = {text for row in readings.values() for text in row["labels_read_twice"] if any(model_name_in(text, name) for name in names)}
        complete = set(readings) == {"initial", "rotated", "zoomed"} and all(row["reading_complete"] for row in readings.values())
        if not viewer.get("browser_interaction_verified") or not complete:
            reason = f"Abweichende Kennungen in Originaltexturen für {expected} benötigen einen eindeutigen Befund an der gerenderten Ansicht."
        elif any(not model_name_in(decisions, label) for label in [expected, *labels]):
            reason = f"Die Originalansicht für {expected} zeigt die abweichenden Aufdrucke {', '.join(sorted(labels))}."
        else:
            continue
        blockers.append(
            {
                "subject": viewer["url"],
                "reason": reason,
                "next_action": "Ansicht und Originaltexturen vergleichen und den belegten Aufdruck in einem sachlichen Besucherhinweis einordnen.",
            }
        )
    return blockers
