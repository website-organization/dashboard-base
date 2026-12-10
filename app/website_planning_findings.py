def blocks_planning_phase(finding, phase):
    if phase == 5 and finding.get("reported_by") == "DESIGN":
        return False
    owner = {5: "DESIGN", 6: "MAPPING", 2: "IMPLEMENTATION"}.get(phase)
    return finding.get("status", "OPEN") == "OPEN" and (owner is None or finding.get("owner", owner) == owner)
