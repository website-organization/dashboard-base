import json


def record_table(records):
    if not isinstance(records, list) or len(records) < 2 or any(not isinstance(record, dict) for record in records):
        return None
    fields = list(records[0])
    if not fields or any(set(record) != set(fields) for record in records):
        return None
    table = {"fields": fields, "rows": [[record[field] for field in fields] for record in records]}
    packed = json.dumps(table, ensure_ascii=False, separators=(",", ":")).encode()
    original = json.dumps(records, ensure_ascii=False, separators=(",", ":")).encode()
    return table if len(packed) < len(original) else None


def table_records(table):
    if not isinstance(table, dict) or set(table) != {"fields", "rows"}:
        raise ValueError("Archiv-Feldtabelle benötigt ihre vollständigen Spalten und Zeilen")
    fields, rows = table["fields"], table["rows"]
    if not isinstance(fields, list) or not fields or any(not isinstance(field, str) for field in fields) or len(set(fields)) != len(fields):
        raise ValueError("Archiv-Feldtabelle benötigt eindeutige ursprüngliche Feldnamen")
    if not isinstance(rows, list) or any(not isinstance(row, list) or len(row) != len(fields) for row in rows):
        raise ValueError("Archiv-Feldtabelle besitzt eine unvollständige Originalzeile")
    return [dict(zip(fields, row, strict=True)) for row in rows]


def restored_archive_groups(groups):
    result = []
    for group in groups:
        items = group["items"]
        if "source_columns" in group:
            sources = table_records(group["source_columns"])
            if len(sources) != len(items) or any("source" in item for item in items):
                raise ValueError("Archiv-Quelltabelle stimmt nicht mit ihren vollständigen Originalpositionen überein")
            items = [{**item, "source": source} for item, source in zip(items, sources, strict=True)]
        restored = []
        for item in items:
            source = item.get("source")
            if group["kind"] == "ARCHIVE_INTEGRITY" and isinstance(source, dict) and "assignment_columns" in source:
                if "assignments" in source:
                    raise ValueError("Archiv-Zuordnung darf nicht gleichzeitig als Liste und Feldtabelle vorliegen")
                source = {key: value for key, value in source.items() if key != "assignment_columns"}
                source["assignments"] = table_records(item["source"]["assignment_columns"])
                item = {**item, "source": source}
            restored.append(item)
        result.append({**{key: value for key, value in group.items() if key != "source_columns"}, "items": restored})
    return result


def compact_archive_groups(groups):
    result = []
    for group in groups:
        items = group["items"]
        if (
            group["kind"] == "ARCHIVED_RESPONSE"
            and all("source" in item for item in items)
            and (table := record_table([item["source"] for item in items]))
        ):
            result.append(
                {**group, "items": [{key: value for key, value in item.items() if key != "source"} for item in items], "source_columns": table}
            )
            continue
        if group["kind"] == "ARCHIVE_INTEGRITY":
            changed = []
            for item in items:
                source = item.get("source")
                if isinstance(source, dict) and "assignment_columns" not in source and (table := record_table(source.get("assignments"))):
                    source = {key: value for key, value in source.items() if key != "assignments"}
                    item = {**item, "source": {**source, "assignment_columns": table}}
                changed.append(item)
            items = changed
        result.append({**group, "items": items})
    if restored_archive_groups(result) != groups:
        raise ValueError("Verdichtete Archivtabellen erhalten nicht sämtliche Originalwerte und Herkunftsstellen")
    return result


def compact_global_archive_references(original):
    groups = original["groups"]
    archive = next((group for group in groups if group["kind"] == "ARCHIVED_RESPONSE"), {})
    if not (table := archive.get("source_columns")) or "resource_key" not in table["fields"]:
        return original
    records = table_records(table)
    items = archive["items"]
    keys = [row["resource_key"] for row in records]
    ids = [row["id"] for row in items]
    key_indices = {key: index for index, key in enumerate(keys)}
    positions = {identifier: index for index, identifier in enumerate(ids)}
    if len(key_indices) != len(items) or len(positions) != len(items):
        return original
    response_table = table
    if all(isinstance(row.get("url"), str) and isinstance(row.get("final_url"), str) for row in records):
        packed = [{**row, "final_url": None if row["url"] == row["final_url"] else row["final_url"]} for row in records]
        if [{**row, "final_url": row["url"] if row["final_url"] is None else row["final_url"]} for row in packed] != records:
            raise ValueError("Antworttabelle erhält nicht sämtliche Redirect-Ziele")
        response_table = record_table(packed) or table
    projected = []
    origins = original["origin_formats"]
    shape = ["collection", "page", "resource_key"]
    origin_format = origins.index(shape) if shape in origins else None
    for group in groups:
        kind = group["kind"]
        selected = group
        if kind == "ARCHIVED_RESPONSE" and response_table != table:
            selected = {**selected, "source_columns": response_table, "same_final_url": "final_url=null bezeichnet unverändert url."}
        if kind == "ARCHIVED_RESPONSE" and origin_format is not None:
            expected = [[origin_format, "archive", None, key] for key in keys]
            if all(row["kind"] == kind and row["origin_rows"] == [origin] for row, origin in zip(items, expected, strict=True)):
                selected = {**selected, "items": [{key: value for key, value in row.items() if key not in {"kind", "origin_rows"}} for row in items]}
        if kind in {"ARCHIVE_INTEGRITY", "SNAPSHOT"} and len(group["items"]) == 1:
            item = group["items"][0]
            source = item["source"]
            if kind == "ARCHIVE_INTEGRITY" and (assignments := source.get("assignment_columns")):
                rows = table_records(assignments)
                if all(row["id"] in positions for row in rows):
                    indices = [{**row, "id": positions[row["id"]]} for row in rows]
                    if [{**row, "id": ids[row["id"]]} for row in indices] != rows:
                        raise ValueError("Archivzuordnung verweist auf fremde Originalantworten")
                    source = {**source, "assignment_columns": record_table(indices), "assignment_id_format": "id ist der nullbasierte Antwortindex."}
            if kind == "SNAPSHOT" and (initial := source.get("resource_keys")) and all(key in key_indices for key in initial):
                indices = [key_indices[key] for key in initial]
                if [keys[index] for index in indices] != initial:
                    raise ValueError("Erstantworten stimmen nicht mit dem Archiv überein")
                source = {**{name: v for name, v in source.items() if name != "resource_keys"}, "original_response_indices": indices}
            selected = {**group, "items": [{**item, "source": source}]}
        projected.append(selected)
    return {
        **original,
        "groups": projected,
        "archive_reference_format": (
            "ARCHIVED_RESPONSE: Fehlende kind und origin_rows sind exakt ARCHIVED_RESPONSE und eine Herkunft archive, page=null, "
            "resource_key aus derselben Zeile source_columns. ARCHIVE_INTEGRITY.assignment_id_format: Jede numerische id verweist "
            "nullbasiert auf items[id].id der Gruppe ARCHIVED_RESPONSE. SNAPSHOT.original_response_indices rekonstruiert resource_keys "
            "in Originalreihenfolge aus source_columns derselben Gruppe. Alle ursprünglichen Zuordnungen und Prüfsummen bleiben erhalten."
        ),
    }
