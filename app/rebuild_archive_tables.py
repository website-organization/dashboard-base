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
