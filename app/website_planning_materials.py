from app.source_function_inventory import inventory_digest


def store_planning_materials(progress, materials):
    value = {"round": progress.state["pipeline"]["round"], "sha256": inventory_digest(materials), "value": materials}
    if progress.state.get("website_planning_materials") != value:
        progress.save("WEBSITE_PLANNING_INPUTS", website_planning_materials=value)


def planning_materials(review):
    saved = review.get("website_planning_materials", {})
    if saved.get("round") != review["pipeline"]["round"] or saved.get("sha256") != inventory_digest(saved.get("value")):
        raise ValueError("Vollständige unveränderte Originalmaterialien der Planungsphasen fehlen")
    return saved["value"]


def retained_mapping_functions(review):
    mapping = review.get("website_planning", {}).get("MAPPING", {})
    if review.get("pipeline", {}).get("policy", 1) < 2:
        return None
    if mapping.get("status") != "COMPLETED" or mapping.get("round") != review["pipeline"]["round"]:
        raise ValueError("Funktionszuordnung benötigt das aktuelle abgeschlossene Mapping")
    return {function["id"] for page in mapping["data"]["pages"] for function in page["functions"]}
