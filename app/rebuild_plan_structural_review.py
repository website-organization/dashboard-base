from app.rebuild_plan_blockers import incomplete_plan_endings, rebuild_scope_blockers
from app.rebuild_plan_protocol import validate_rebuild_plan


def structural_review_evidence(context, plan, original):
    record = validate_rebuild_plan(plan, context)
    route_count = len(context.get("related_original_pages", []))
    return {
        "server_verified_structure": {
            "input_sha256": record["input_sha256"],
            "plan_sha256": record["plan_sha256"],
            "original_positions": context["required_positions"],
            "original_occurrences": context["required_occurrences"],
            "function_decisions": len(plan["capabilities"]),
            "finding_decisions": len(plan["findings"]),
            "related_routes": route_count,
            "structural_blockers": rebuild_scope_blockers(record, context) + incomplete_plan_endings(plan),
            "source_route": original.get("path"),
        },
        "independent_semantic_review": (
            "Die Serverprüfung hat Positions- und Funktions-IDs, erlaubte Methoden, Pflichtbefunde und die formalen Entscheidungsschemata "
            "geprüft. Wiederhole keine ID-Zählung. Prüfe unabhängig an den vollständigen Originalbelegen, ob jede Zuordnung ihren Inhalt "
            "fachlich abdeckt und ob Inhalte, Bedienzustände, Sprache, Navigation, Medien und Qualitätsnachweise stimmen. "
            "Das Prüfresultat benötigt weiterhin alle Pflichtbewertungen und jeden semantischen oder strukturellen Mangel. "
            "Setze coverage_complete nur, wenn die formale Zuordnung und ihre inhaltliche Abdeckung bestätigt sind. "
            "Sperren aus der Serverprüfung müssen im Ergebnis gewahrt bleiben."
        ),
    }
