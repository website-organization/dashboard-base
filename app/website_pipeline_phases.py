legacy_phases = ("Erfassung", "Nachbauplanung", "Umsetzung", "Prüfplanerstellung", "Prüfung")
planning_phases = {0: "Erfassung", 5: "Design", 6: "Mapping", 1: "Seitenpläne", 2: "Umsetzung", 3: "Prüfplanerstellung", 4: "Prüfung"}


def phase_order(pipeline):
    if pipeline.get("policy") == 8:
        return (5, 0, 9, 2, 7, 4)
    if pipeline.get("policy") == 7:
        return (0, 2, 7, 4)
    if pipeline.get("policy", 1) >= 6:
        return (0, 5, 6, 9, 2, 7, 4)
    if pipeline.get("policy", 1) >= 5:
        return (0, 5, 6, 2, 7, 4)
    if pipeline.get("policy", 1) >= 4:
        return (0, 5, 6, 2, 7, 4, 8)
    if pipeline.get("policy", 1) >= 3:
        return (0, 5, 6, 1, 2, 7, 4, 8)
    order = list(planning_phases) if pipeline.get("policy", 1) >= 2 else list(range(len(legacy_phases)))
    if pipeline.get("technical_cleanup_policy"):
        order.insert(order.index(3), 7)
    return tuple(order)


def phase_label(pipeline, index):
    if pipeline.get("policy") == 8:
        return {5: "Design", 0: "Planung", 9: "Medienaufbereitung", 2: "Umsetzung", 7: "Technische Prüfung", 4: "Prüfung"}[index]
    if pipeline.get("policy") == 7:
        return {0: "Planung", 2: "Umsetzung", 7: "Technische Bereinigung", 4: "Prüfung"}[index]
    if index == 9:
        return "Medienaufbereitung"
    if index == 8:
        return "Korrekturplanung"
    if index == 7:
        return "Technische Bereinigung"
    return planning_phases[index] if pipeline.get("policy", 1) >= 2 else legacy_phases[index]


def phase_position(pipeline, phase=None):
    return phase_order(pipeline).index(pipeline["phase"] if phase is None else phase)
