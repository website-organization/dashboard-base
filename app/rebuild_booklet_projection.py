from itertools import groupby

from app.rebuild_archive_tables import record_table, table_records
from app.rebuild_measurement_columns import encoded_size


def booklet_resource_rows(resources):
    if not isinstance(resources, dict) or any(not isinstance(item, dict) or "archive_url" in item for item in resources.values()):
        return None
    rows = []
    for address, resource in resources.items():
        if "url" not in resource or "final_url" not in resource:
            return None
        row = {key: value for key, value in resource.items() if key not in {"url", "final_url"} or value != address}
        rows.append({"archive_url": address, **row})
    blocks = []
    for _, items in groupby(rows, key=lambda item: sorted(item)):
        values = list(items)
        table = record_table(values)
        blocks.append(table if table else {"records": values})
    restored = {}
    for block in blocks:
        for row in block["records"] if "records" in block else table_records(block):
            address = row["archive_url"]
            restored[address] = {"url": address, "final_url": address, **{key: value for key, value in row.items() if key != "archive_url"}}
    if restored != resources:
        raise ValueError("Die Broschürentabelle muss alle Originaldateien einschließlich Weiterleitungen und Prüfsummen erhalten")
    return blocks if encoded_size(blocks) < encoded_size(resources) else None


def booklet_action_rows(actions):
    if not isinstance(actions, list) or any(not isinstance(action, dict) or "location" not in action for action in actions):
        return None
    details = record_table([{key: value for key, value in action.items() if key != "location"} for action in actions])
    locations = record_table([action["location"] for action in actions])
    if not details or not locations:
        return None
    restored = [{**row, "location": location} for row, location in zip(table_records(details), table_records(locations), strict=True)]
    if restored != actions:
        raise ValueError("Broschürenaktionen müssen ihre genauen Seiten, Zieladressen und bedienbaren Bildbereiche behalten")
    return {"actions": details, "locations": locations}


def compact_booklet_projection(context):
    if not context.get("linked_booklets") or "booklet_table_format" in context:
        return context
    publications = []
    for original in context["linked_booklets"]:
        booklet = dict(original)
        if "archive_resource_rows" not in booklet and (resources := booklet_resource_rows(booklet.get("archive_resources"))):
            del booklet["archive_resources"]
            booklet["archive_resource_rows"] = resources
        if "action_rows" not in booklet and (actions := booklet_action_rows(booklet.get("actions"))):
            del booklet["actions"]
            booklet["action_rows"] = actions
        publications.append(booklet)
    result = {
        **context,
        "linked_booklets": publications,
        "booklet_table_format": (
            "Originalbroschüren: fields benennt die Spalten der rows. Unter action_rows gehören die i-te Aktion und ihr i-ter Bildbereich "
            "in locations zusammen. Jede Zuordnung mit Seite, Koordinaten und Ziel bleibt einzeln prüfbar. archive_resource_rows enthält "
            "die Originaldateien in Reihenfolge als Tabellen oder unter records. archive_url ist der Schlüssel in archive_resources "
            "und ersetzt genau die weggelassenen Felder url und final_url. Abweichende Zieladressen stehen ausdrücklich in der Zeile."
        ),
    }
    original_size = encoded_size(context["linked_booklets"])
    packed_size = encoded_size(publications) + encoded_size({"booklet_table_format": result["booklet_table_format"]})
    return result if packed_size < original_size else context
