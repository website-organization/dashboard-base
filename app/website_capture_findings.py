import json

from app.source_function_inventory import inventory_digest


def capture_findings(state):
    result = []

    def remember(path, value):
        evidence = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        kind = value.get("kind") if isinstance(value, dict) else None
        problem = str(value.get("reason") or value.get("message") or kind or evidence) if isinstance(value, dict) else evidence
        result.append(
            {
                "id": "capture-" + inventory_digest({"path": path, "finding": value}),
                "status": "OPEN",
                "problem": problem,
                "evidence": evidence,
                "path": path,
                "expected": "Erfassungsbefund nachvollziehbar klären und im weiteren Ablauf vollständig berücksichtigen",
            }
        )

    source = state.get("source", {})
    for index, value in enumerate(source.get("capture_findings", [])):
        remember("source/capture_findings/" + str(index), value)
    for url in source.get("capture_pending", []):
        remember("source/capture_pending", "Erfassung steht noch aus: " + url)
    for value in source.get("unavailable_pages", []):
        remember("source/unavailable_pages", value)
    audit = state.get("original_audit", {})
    for page, summary in audit.get("pages", {}).items():
        for value in summary.get("findings", []):
            remember("original_audit/pages/" + page, value)
    for page, failure in audit.get("failures", {}).items():
        remember("original_audit/failures/" + page, failure)
    for index, value in enumerate(audit.get("limitations", [])):
        remember("original_audit/limitations/" + str(index), value)
    for url, response in state.get("original_resources", {}).get("responses", {}).items():
        if response.get("status") == "UNAVAILABLE":
            remember("original_resources/" + url, response)
    return result
