from app.agent_files import website_path


def designed_original_paths(review):
    if review.get("pipeline", {}).get("policy", 1) < 2:
        return None
    stages = review.get("website_planning", {})
    mapping = stages.get("MAPPING", {})
    if mapping.get("status") != "COMPLETED" or mapping.get("round") != review["pipeline"]["round"]:
        raise ValueError("Zielseiten benötigen das aktuelle abgeschlossene Mapping")
    paths = {page["id"]: page["path"] for page in stages["DESIGN"]["data"]["pages"]}
    routes = mapping["data"]["routes"]
    expected = {str(index) for index in range(len(review["source"]["pages"]))}
    if routes.keys() != expected:
        raise ValueError("Mapping benötigt die Linkzuordnung sämtlicher Originalseiten")
    return {key: website_path(paths[entry["page_id"]]) for key, entry in routes.items()}


def designed_generation_paths(review, start, end):
    if review.get("pipeline", {}).get("policy", 1) < 2:
        return None
    mapping = review.get("website_planning", {}).get("MAPPING", {})
    if mapping.get("status") != "COMPLETED" or mapping.get("round") != review["pipeline"]["round"]:
        raise ValueError("Generierung benötigt das aktuelle abgeschlossene Mapping")
    data = mapping["data"]
    primary = {entry["page_id"] for key, entry in data["routes"].items() if start <= int(key) < end}
    return [
        page["path"]
        for page in data["pages"]
        if page["id"] in primary or any(start <= index < end for index in page["source_pages"]) or not page["source_pages"] and start == 0
    ]
