import json

from app.source_function_inventory import inventory_digest


def capture_findings(state):
    result = []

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
    for index, value in enumerate(source.get("capture_findings", [])):
        remember("source/capture_findings/" + str(index), value)
    for url in source.get("capture_pending", []):
        remember("source/capture_pending", "Erfassung steht noch aus: " + url)
    for value in source.get("unavailable_pages", []):
        classification = "ORIGINAL_RESOURCE_UNAVAILABLE" if value.get("status") in {404, 410} else None
        remember("source/unavailable_pages", value, classification)
    audit = state.get("original_audit", {})
    for page, summary in audit.get("pages", {}).items():
        for value in summary.get("findings", []):
            remember("original_audit/pages/" + page, value)
    for page, failure in audit.get("failures", {}).items():
        remember("original_audit/failures/" + page, failure)
    for index, value in enumerate(audit.get("limitations", [])):
        known = {"ORIGINAL_RESPONSE_HEADERS_AND_SESSIONS_NOT_REPLAYED", "INTERACTION_STATES_REQUIRE_SEPARATE_PROOF"}
        remember("original_audit/limitations/" + str(index), value, "CAPTURE_LIMITATION" if value in known else None)
    for url, response in state.get("original_resources", {}).get("responses", {}).items():
        if response.get("status") == "UNAVAILABLE":
            classification = "ORIGINAL_RESOURCE_UNAVAILABLE" if response.get("http_status") in {404, 410} else None
            remember("original_resources/" + url, response, classification)
    return result
