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
    return instructions


def bound_scope_instructions(context):
    instructions = rebuild_scope_instructions(context)
    expected = inventory_digest(instructions) if instructions else None
    if context.get("scope_policy_sha256") != expected:
        raise ValueError("Bereichsspezifische Planungsregeln stimmen nicht mit den gesicherten Eingaben überein")
    return instructions
