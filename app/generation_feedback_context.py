from app.source_function_inventory import inventory_digest


def generation_feedback_context(review, feedback):
    previous = review.get("acceptance", {}).get("plan", {}).get("identity", {}).get("rebuild")
    current = inventory_digest(review.get("rebuild_plan"))
    if not feedback or not previous or previous == current:
        return {}
    return {
        "validation_feedback_context": {
            "reported_rebuild_sha256": previous,
            "current_rebuild_sha256": current,
            "instruction": "Die Befunde stammen aus einem früheren Nachbauplan. Behebe weiterhin gültige Fehler anhand des aktuellen "
            "freigegebenen Plans und seiner Originalbelege. Wenn eine Anforderung inzwischen begründet ersetzt oder ausgelassen wurde, "
            "führe sie nicht wegen des alten Befunds wieder ein. Die neue vollständige Prüfung bewertet den aktuellen Plan und Dateistand.",
        }
    }
