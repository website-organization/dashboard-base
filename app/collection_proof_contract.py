import re

collection_control_checks = {key: "PASSED" for key in ["activation", "zoom", "bounds", "filter", "fullscreen", "search", "location", "measurement"]}
collection_entry_checks = {key: "PASSED" for key in ["text", "images", "links", "layout", "keyboard", "marker"]}


def validate_collection_view(values, contracts):
    if not isinstance(values, list) or len(values) != len(contracts):
        raise ValueError("Browseransicht benötigt ihre vollständigen Original-Standortkartennachweise")
    known = set()
    for value in values:
        if not isinstance(value, dict) or set(value) != {"id", "case_id", "contract_sha256", "entries", "controls", "backgrounds"}:
            raise ValueError("Standortkartennachweis enthält keine vollständigen gebundenen Originaldaten")
        identifier = value["id"]
        if not isinstance(identifier, str) or identifier not in contracts or identifier in known:
            raise ValueError("Standortkartennachweis besitzt fremde oder doppelte Originalzuordnungen")
        known.add(identifier)
        contract = contracts[identifier]
        expected_controls = {**collection_control_checks, **({"print": "PASSED"} if contract.get("print_policy") == 1 else {})}
        if contract.get("export_points"):
            expected_controls["data_exports"] = "PASSED"
        if contract.get("backup_sha256"):
            expected_controls["map_backup"] = "PASSED"
        if contract.get("layers"):
            expected_controls["layers"] = "PASSED"
        if any(value[key] != contract[key] for key in ["id", "case_id", "contract_sha256"]) or value["controls"] != expected_controls:
            raise ValueError("Standortkartennachweis gehört nicht zur vollständig bedienten aktuellen Originalkarte")
        entries, backgrounds = value["entries"], value["backgrounds"]
        if not isinstance(entries, list) or len(entries) != len(contract["entries"]):
            raise ValueError("Standortkartennachweis lässt ursprüngliche Standorte aus")
        for entry, expected in zip(entries, contract["entries"], strict=True):
            if not isinstance(entry, dict) or set(entry) != {"id", "source_sha256", "images", "checks"}:
                raise ValueError("Originalstandort besitzt keinen vollständigen eigenen Nachweis")
            if any(entry[key] != expected[key] for key in ["id", "source_sha256"]) or entry["checks"] != collection_entry_checks:
                raise ValueError("Originalstandort wurde nicht vollständig am aktuellen Original geprüft")
            if type(entry["images"]) is not int or entry["images"] != len(expected["images"]):
                raise ValueError("Originalstandort besitzt keinen vollständigen Bildnachweis")
        if not isinstance(backgrounds, list) or len(backgrounds) != len(contract["backgrounds"]):
            raise ValueError("Standortkartennachweis lässt angebotene Kartenhintergründe ungeprüft")
        for background, expected in zip(backgrounds, contract["backgrounds"], strict=True):
            if not isinstance(background, dict) or set(background) != {"id", "tile_sha256"} or background["id"] != expected["id"]:
                raise ValueError("Kartenhintergrund besitzt keinen eigenen aktuellen Darstellungsnachweis")
            if not isinstance(background["tile_sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", background["tile_sha256"]):
                raise ValueError("Tatsächlich geladene Kartenkacheln wurden nicht nachgewiesen")
