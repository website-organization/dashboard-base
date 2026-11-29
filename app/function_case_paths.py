def required_case_paths(inventory):
    return {
        entry["id"]: {entry["source"]["target_path"]} if entry["source"].get("target_path") else {page["path"], *page.get("additional_paths", [])}
        for page in inventory["pages"]
        for entry in page["capabilities"]
    }
