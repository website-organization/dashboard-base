from app.source_function_inventory import inventory_digest


def bound_scope_instructions(context):
    from app.rebuild_scope_policy import rebuild_scope_instructions

    instructions = rebuild_scope_instructions(context)
    if context.get("scope_policy_sha256") != (inventory_digest(instructions) if instructions else None):
        raise ValueError("Bereichsspezifische Planungsregeln stimmen nicht mit den gesicherten Eingaben überein")
    return instructions
