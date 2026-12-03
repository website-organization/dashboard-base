def mapping_functions(functions, elements, page_ids):
    pages = {identifier: [] for identifier in page_ids}
    dispositions = {}
    for function in functions:
        positions = [elements[identifier] for identifier in function["visitor_positions"] if identifier in elements]
        reasons = list(dict.fromkeys(position["reason"] for position in positions))
        targets = {placement["page_id"] for position in positions for placement in position["placements"]}
        for identifier in page_ids:
            if identifier in targets:
                pages[identifier].append({**function, "mapping_reason": "Aus den Katalogzuordnungen abgeleitet: " + " · ".join(reasons)})
        if targets:
            continue
        discarded = positions and all(position["necessity"] == "UNNECESSARY" and position["treatment"] == "DISCARD" for position in positions)
        dispositions[function["id"]] = {
            "id": function["id"],
            "decision": "UNNECESSARY" if discarded else "UNRESOLVED",
            "reason": " · ".join(reasons) if discarded else "Keine zugeordnete Funktionsposition im abgeschlossenen Katalogmapping vorhanden.",
        }
    return pages, dispositions
