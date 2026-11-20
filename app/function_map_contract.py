def function_map_contract(page):
    maps = page.get("maps", [])
    if not maps:
        return {}
    return {
        "map_test_contract": {
            "policy": 1,
            "exactly_one_frame_step_per_map_across_all_cases": True,
            "all_listed_capabilities_reference_that_same_case_id": True,
            "before_and_after_assertions_required": True,
            "selector_must_identify_actual_visible_website_iframe": True,
            "maps": [
                {
                    "capability_ids": [entry["id"], entry["dependency_id"]],
                    "frame_step": {"kind": "frame", "value": entry["frame_url"], "attribute": ""},
                    "route_url": entry["route_url"],
                }
                for entry in maps
            ],
        }
    }
