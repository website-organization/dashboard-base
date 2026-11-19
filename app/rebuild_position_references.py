import json


def decode_original_positions(capability, groups):
    if "original_position_indices" not in capability:
        return capability.get("original_positions")
    if "original_positions" in capability:
        raise ValueError("Originalfunktionsreferenz besitzt widersprüchliche Positionslisten")
    identifiers = [item["id"] for group in groups for item in group["items"]]
    indices = capability["original_position_indices"]
    if not isinstance(indices, list) or any(type(index) is not int or not 0 <= index < len(identifiers) for index in indices):
        raise ValueError("Originalfunktionsreferenz besitzt einen ungültigen Originalpositionsindex")
    return [identifiers[index] for index in indices]


def compact_position_references(capabilities, groups):
    identifiers = [item["id"] for group in groups for item in group["items"]]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Originalfunktionsreferenzen benötigen eindeutige ursprüngliche Positionen")
    lookup = {identifier: index for index, identifier in enumerate(identifiers)}
    result = []
    for capability in capabilities:
        values = capability.get("original_positions")
        if values is None:
            result.append(capability)
            continue
        if not isinstance(values, list) or any(not isinstance(value, str) or value not in lookup for value in values):
            raise ValueError("Originalfunktion verweist auf fehlende oder fremde Originalpositionen")
        indices = [lookup[value] for value in values]
        selected = {**capability}
        if len(json.dumps(indices)) + 24 < len(json.dumps(values)) + 19:
            selected.pop("original_positions")
            selected["original_position_indices"] = indices
        if decode_original_positions(selected, groups) != values:
            raise ValueError("Verdichtete Originalfunktionsreferenzen stimmen nicht mit ihren vollständigen Ursprungspositionen überein")
        result.append(selected)
    return result
