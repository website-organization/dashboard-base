import re
from collections import defaultdict

capability_fields = {"form": "forms", "control": "interactive_elements", "script": "scripts", "panorama": "panoramas"}


def original_scope_groups(items):
    groups = defaultdict(list)
    for item in items:
        groups[item["kind"]].append(item)
    return [{"kind": kind, "items": sorted(values, key=lambda item: item["id"]), "positions": len(values)} for kind, values in sorted(groups.items())]


def original_capability_references(capability, items, original):
    match = re.fullmatch(r"p([0-9]+):(form|control|script|panorama)([0-9]+)", capability["id"])
    if not match:
        raise ValueError("Nachbauplan benötigt eine eindeutig inventarisierte Originalfunktion")
    page, kind, index = int(match[1]), match[2], int(match[3])
    fields = {capability_fields[kind]: {index}}
    if kind == "control":
        fields["catalog_states"] = {position for position, entry in enumerate(original.get("catalog_states", [])) if entry["control"] == index}
        fields["embedded_maps"] = {position for position, entry in enumerate(original.get("embedded_maps", [])) if entry["control"] == index}
        fields["embedded_map_assets"] = {
            position for position, entry in enumerate(original.get("embedded_map_assets", [])) if entry["control"] == index
        }
    references = [
        item["id"]
        for item in items
        if any(
            origin.get("page") == page and origin["collection"] == "source" and origin.get("position") in fields.get(origin.get("field"), set())
            for origin in item["origins"]
        )
    ]
    if not references:
        field = {"control": "rendered_control_positions", "form": "rendered_form_positions"}.get(kind, "")
        reference = original.get(field, {}).get(str(index))
        if reference and any(item["id"] == reference for item in items):
            references = [reference]
        else:
            raise ValueError("Nachbauplan kann eine Originalfunktion keiner gesicherten Originalposition zuordnen")
    return {"id": capability["id"], "kind": capability["kind"], "original_positions": references, "source": capability["source"]}
