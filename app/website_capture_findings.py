import json

from app.source_capture_classification import recorded_original_problem
from app.source_capture_policy import capture_observation_kind, collects_function_intent, comparison_finding_kinds
from app.source_function_inventory import inventory_digest
from app.source_style_findings import unavailable_original_styles


def capture_findings(state):
    result = []
    collection_only = collects_function_intent(state)

    def remember(path, value, classification=None):
        evidence = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        kind = value.get("kind") if isinstance(value, dict) else None
        problem = str(value.get("reason") or value.get("message") or kind or evidence) if isinstance(value, dict) else evidence
        result.append(
            {
                "id": "capture-" + inventory_digest({"path": path, "finding": value}),
                "status": "DOCUMENTED" if classification else "OPEN",
                "problem": problem,
                "evidence": evidence,
                "path": path,
                "expected": "Erfassungsbefund nachvollziehbar klären und im weiteren Ablauf vollständig berücksichtigen",
                **({"kind": kind} if kind else {}),
                **(
                    {
                        "classification": classification,
                        "expected": "Originalbefund und Erfassungsgrenze erhalten; keine fehlenden Inhalte oder erfolgreiche Abrufe erfinden",
                    }
                    if classification
                    else {}
                ),
            }
        )

    source = state.get("source", {})
    unavailable_styles = unavailable_original_styles(state)
    for index, value in enumerate(source.get("capture_findings", [])):
        classification = "ORIGINAL_STYLESHEET_UNAVAILABLE" if value in unavailable_styles else None
        if collection_only and isinstance(value, str) and ": styles: " in value:
            classification = classification or "ORIGINAL_RESOURCE_UNAVAILABLE"
        if (
            collection_only
            and isinstance(value, str)
            and value.endswith(
                (
                    ": scripts: Website-Verbindung nicht verfügbar",
                    ": scripts: Website konnte nicht vollständig eingelesen werden",
                    ": panoramas: Originalskripte noch nicht vollständig erfasst",
                    ": catalogs: Originalskripte noch nicht vollständig erfasst",
                    ": maps: Originalskripte noch nicht vollständig erfasst",
                )
            )
        ):
            classification = "CAPTURE_LIMITATION"
        remember("source/capture_findings/" + str(index), value, classification)
    for url in source.get("capture_pending", []):
        remember("source/capture_pending", "Erfassung steht noch aus: " + url)
    for value in source.get("unavailable_pages", []):
        classification = "ORIGINAL_RESOURCE_UNAVAILABLE" if collection_only or value.get("status") in {404, 410} else None
        remember("source/unavailable_pages", value, classification)
    audit = state.get("original_audit", {})
    for page, summary in audit.get("pages", {}).items():
        for value in summary.get("findings", []):
            kind = value.get("kind", "")
            if collection_only and kind in comparison_finding_kinds:
                continue
            classification = recorded_original_problem(state, summary, value)
            if collection_only and capture_observation_kind(kind):
                classification = classification or "CAPTURE_OBSERVATION"
            remember("original_audit/pages/" + page, value, classification)
    for page, failure in audit.get("failures", {}).items():
        remember("original_audit/failures/" + page, failure)
    for index, value in enumerate(audit.get("limitations", [])):
        known = {
            "ORIGINAL_RESPONSE_HEADERS_AND_SESSIONS_NOT_REPLAYED",
            "INTERACTION_STATES_REQUIRE_SEPARATE_PROOF",
            "FUNCTION_INTENT_ONLY",
            "NO_ORIGINAL_EXECUTION_PROOF",
        }
        remember("original_audit/limitations/" + str(index), value, "CAPTURE_LIMITATION" if value in known else None)
    for url, response in state.get("original_resources", {}).get("responses", {}).items():
        if response.get("status") == "UNAVAILABLE":
            classification = "ORIGINAL_RESOURCE_UNAVAILABLE" if collection_only or response.get("http_status") in {404, 410} else None
            remember("original_resources/" + url, response, classification)
    return result
