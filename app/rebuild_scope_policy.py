from app.source_function_inventory import inventory_digest
from app.source_map_instructions import map_planning_instructions


def rebuild_scope_instructions(context):
    instructions = ""
    if any(entry.get("archive_execution") for entry in context.get("visual_evidence", [])):
        instructions += (
            " visual_evidence.archive_execution bindet gespeicherte Original-Skriptfehler an den vollständigen Archivbrowserbeleg. "
            "Beachte dessen Grenzen: Ein Replay-Fehler beweist weder einen aktuellen Originaldefekt noch eine funktionsfähige Quellkonfiguration. "
        )
    if context.get("prepared_materials", {}).get("map_replacements"):
        instructions += map_planning_instructions
    if context.get("original_link_corrections"):
        instructions += (
            " original_link_corrections enthält eng begrenzte belegte Korrekturen: Ein als eigener Domainname beschrifteter Link "
            "führt auf /undefined oder /null und wurde dort tatsächlich mit HTTP404/410 erfasst. Die unveränderte Rohquelle bleibt erhalten. "
            "Plane für diese konkreten Originalpositionen REVISE zum gesicherten Homepageziel unter target, bei unveränderter Beschriftung. "
            "Prüfe Adresse, ursprünglichen Fehlerstatus, Herkunft und erreichbares lokales Ziel; andere defekte Links sind nicht freigegeben. "
        )
    return instructions


def bound_scope_instructions(context):
    instructions = rebuild_scope_instructions(context)
    expected = inventory_digest(instructions) if instructions else None
    if context.get("scope_policy_sha256") != expected:
        raise ValueError("Bereichsspezifische Planungsregeln stimmen nicht mit den gesicherten Eingaben überein")
    return instructions
