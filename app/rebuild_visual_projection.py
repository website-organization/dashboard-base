from app.rebuild_archive_tables import record_table, table_records


def compact_visual_projection(context):
    materials = context.get("prepared_materials")
    if not isinstance(materials, dict):
        return context
    result = dict(context)
    projected = dict(materials)
    for local, field in (("prepared_visuals", "prepared_visual_evidence"), ("original_views", "visual_evidence")):
        evidence = context.get(field)
        if isinstance(evidence, list) and evidence and materials.get(local) == evidence:
            projected[local] = {"same_as_context_field": field}
    if projected != materials:
        result["prepared_materials"] = projected
        result["visual_reference_format"] = (
            "same_as_context_field verweist auf das gleichnamige vollständige Feld dieses Seitenkontexts, auch in eingebetteten Seiten."
        )
    visuals = context.get("prepared_visual_evidence")
    if not isinstance(visuals, list):
        return result
    packed = []
    for visual in visuals:
        if isinstance(visual, dict) and "member_columns" not in visual and (table := record_table(visual.get("members"))):
            if table_records(table) != visual["members"]:
                raise ValueError("Bildtabelle muss jede Originalzuordnung in ursprünglicher Reihenfolge enthalten")
            packed.append({**{key: value for key, value in visual.items() if key != "members"}, "member_columns": table})
        else:
            packed.append(visual)
    if packed != visuals:
        result["prepared_visual_evidence"] = packed
        result["visual_member_format"] = (
            "member_columns enthält die vollständigen members des Übersichtsbilds. Jede Zeile in rows ist ein Bild in Originalreihenfolge, "
            "mit den benannten Spalten aus fields. Quellen, Bildausschnitte, Prüfsummen und Abmessungen gehören jeweils zur selben Zeile."
        )
    return result
