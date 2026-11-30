from app.artifact_dependencies import page_artifact_files
from app.function_reuse_requirements import contract_requirements, page_requirements
from app.source_function_inventory import inventory_digest


def case_execution_fingerprint(review, page, scenario):
    for step in scenario["steps"]:
        value = step.get("value", "")
        if step["kind"] in {"frame", "url"} and value.startswith(("https://", "http://")):
            return None
    files = review.get("validated_artifact", {}).get("files", {})
    if not files:
        return None
    own_page = {**page, "path": scenario["path"]}
    payload = review.get("function_contracts", {}).get(str(page["source_page"]), {}).get("payload", {})
    selected = {
        name: [entry for entry in payload.get(name, []) if entry.get("case_id") == scenario["id"]]
        for name in ("tours", "downloads", "forms", "catalogs", "collections")
    }
    scoped = {**review, "function_contracts": {str(page["source_page"]): {"payload": selected}}}
    dependencies = page_artifact_files(scoped, own_page, {"cases": [scenario]})
    return inventory_digest(
        {
            "policy": 1,
            "files": dependencies,
            "case": scenario,
            "original": review["source"]["pages"][page["source_page"]],
            "requirements": page_requirements(review, page),
            "contracts": contract_requirements(selected),
            "program": review.get("function_planning", {}).get("program_sha256"),
        }
    )
