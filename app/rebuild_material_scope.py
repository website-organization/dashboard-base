def original_material_values(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from original_material_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from original_material_values(child)
