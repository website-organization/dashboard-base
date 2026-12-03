def blocks_planning_phase(finding, phase):
    owner = {5: "DESIGN", 6: "MAPPING", 2: "IMPLEMENTATION"}.get(phase)
    return finding.get("status", "OPEN") == "OPEN" and (owner is None or finding.get("owner", owner) == owner)
