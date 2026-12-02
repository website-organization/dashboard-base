from app.source_function_inventory import inventory_digest


def planned_page_ownership(review):
    if review.get("pipeline", {}).get("policy", 1) < 2:
        return {}
    mapping = review.get("website_planning", {}).get("MAPPING", {})
    if mapping.get("status") != "COMPLETED" or mapping.get("round") != review["pipeline"]["round"]:
        raise ValueError("Seitenherkunft benötigt das aktuelle abgeschlossene Mapping")
    return {
        page["path"]: {
            "path": page["path"],
            "source_pages": sorted(
                set(page["source_pages"]) | {int(key) for key, entry in mapping["data"]["routes"].items() if entry["page_id"] == page["id"]}
            ),
            "reason": "Verbindliche Zuordnung der Originalelemente im Mapping",
            "input_sha256": inventory_digest({"page": page, "mapping_sha256": mapping["data_sha256"]}),
        }
        for page in mapping["data"]["pages"]
    }
