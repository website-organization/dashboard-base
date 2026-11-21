import hashlib


def generation_component_contracts(review):
    plan = review.get("rebuild_plan", {})
    if not review.get("panorama_bindings") or plan.get("status") != "APPROVED":
        return []
    paths = {"shared/panorama.ts", "shared/panorama-types.ts"}
    result = []
    for entry in plan.get("materials", {}).get("components", []):
        if entry.get("path") not in paths:
            continue
        content = entry.get("content")
        if not isinstance(content, str) or not content or len(content.encode()) > 131072 or entry.get("partial"):
            raise ValueError("Generierung benötigt den vollständigen aktuell freigegebenen gemeinsamen Komponentenvertrag")
        result.append({"path": entry["path"], "content": content, "sha256": hashlib.sha256(content.encode()).hexdigest()})
    if {entry["path"] for entry in result} != paths or len(result) != len(paths):
        raise ValueError("Generierung benötigt sämtliche aktuell freigegebenen Panorama-Aufrufe und TypeScript-Typen")
    return result
