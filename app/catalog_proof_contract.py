def validate_catalog_view(values, contracts):
    if not isinstance(values, list) or len(values) != len(contracts):
        raise ValueError("Browseransicht benötigt ihre vollständigen Original-Katalognachweise")
    recorded = set()
    checks = {key: "PASSED" for key in ["text", "images", "links", "layout", "keyboard"]}
    for value in values:
        if not isinstance(value, dict) or set(value) != {"id", "case_id", "contract_sha256", "states", "navigation", "controls"}:
            raise ValueError("Katalognachweis benötigt seine vollständigen aktuellen Zustands- und Navigationsdaten")
        if value["controls"] != {key: "PASSED" for key in ["fragments", "selection", "print"]}:
            raise ValueError("Katalognachweis benötigt tatsächlich geprüfte Sprungziele, Auswahl und Druckinformationen")
        identifier = value["id"]
        if not isinstance(identifier, str) or identifier not in contracts or identifier in recorded:
            raise ValueError("Katalognachweis besitzt fremde oder doppelte Originalzuordnungen")
        recorded.add(identifier)
        contract = contracts[identifier]
        if any(value[key] != contract[key] for key in ["id", "case_id", "contract_sha256"]):
            raise ValueError("Katalognachweis gehört zu einem anderen Originalstand oder Browserfall")
        states = value["states"]
        if not isinstance(states, list) or len(states) != len(contract["entries"]):
            raise ValueError("Katalognachweis besitzt fehlende oder fremde Originalzustände")
        for state, expected in zip(states, contract["entries"], strict=True):
            if not isinstance(state, dict) or set(state) != {"id", "response_sha256", "products", "checks"}:
                raise ValueError("Original-Anwendungsfall besitzt keinen vollständigen Zustandsnachweis")
            if any(state[key] != expected[key] for key in ["id", "response_sha256"]) or state["checks"] != checks:
                raise ValueError("Original-Anwendungsfall wurde nicht vollständig am aktuellen Original geprüft")
            if type(state["products"]) is not int or state["products"] != len(expected["products"]):
                raise ValueError("Original-Anwendungsfall besitzt keinen vollständigen Produktnachweis")
        paths = {product["path"] for entry in contract["entries"] for product in entry["products"]}
        if any(not entry["products"] for entry in contract["entries"]):
            paths.add(contract["contact"]["href"])
        if value["navigation"] != sorted(paths):
            raise ValueError("Original-Katalogziele besitzen keinen vollständigen tatsächlich geklickten Navigationsnachweis")
