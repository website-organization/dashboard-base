bitmap_label_height = 24


def bitmap_overview_layout(members):
    if not members or len(members) > 32:
        raise ValueError("Medienübersicht benötigt einen vollständigen begrenzten Bildsatz")
    canvas_width = max(2048, max(member["width"] + 16 for member in members))
    canvas_height = max(2048, max(member["height"] + 44 for member in members))
    if max(canvas_width, canvas_height) > 4096:
        raise ValueError("Unverkleinerte Medienübersicht benötigt getrennte vollständig belegte Bildausschnitte")
    positions, left, top, row_height, width = [], 8, 8, 0, 64
    for member in members:
        tile_width, tile_height = max(200, member["width"]), member["height"] + bitmap_label_height + 4
        if left + tile_width > canvas_width - 8:
            left, top, row_height = 8, top + row_height + 8, 0
        positions.append((left, top))
        width = max(width, left + tile_width + 8)
        left += tile_width + 8
        row_height = max(row_height, tile_height)
    height = max(64, top + row_height + 8)
    if height > canvas_height:
        raise ValueError("Medienübersicht benötigt getrennte vollständige Bildgruppen")
    return positions, (width, height)


def original_bitmap_regions(context, targets):
    regions = []
    offset = len(context.get("visual_evidence", []))
    for index, entry in enumerate(context.get("prepared_visual_evidence", []), offset):
        if entry.get("kind") != "ORIGINAL_BITMAP_OVERVIEW" or not targets:
            continue
        members = entry["members"]
        positions, size = bitmap_overview_layout(members)
        if size != (entry["width"], entry["height"]):
            raise ValueError("Bildkoordinaten passen nicht zur gebundenen Originalübersicht")
        for item, (left, top) in zip(members, positions, strict=True):
            target = targets.get(item["path"])
            if target is None:
                continue
            if target["sha256"] != item["sha256"]:
                raise ValueError("Bildausschnitt und gebundene Originaldatei haben verschiedene Prüfsummen")
            regions.append({"path": item["path"], "image": index, "box": [left, top + bitmap_label_height, item["width"], item["height"]]})
    if not regions:
        return {}
    return {
        "original_bitmap_regions": regions,
        "bitmap_reading_instructions": (
            "Die Koordinaten benennen die Originalpixel jeder Datei im zugehörigen Bildanhang. "
            "Nutze inspect_source_image mit image und box, bei Bedarf mit einem kleineren Ausschnitt innerhalb dieser Box. "
            "Für kontrastarme Aufschriften denselben engen Ausschnitt in Originalfarbe sowie optional mit faint_text=true prüfen. "
            "Die Kontrastansicht verändert nur Helligkeitsabstände der Prüfkopie. Unsichere Buchstaben nicht ergänzen. "
            "Bei einem strittigen Bildwort die konkrete Datei und die geprüfte Wortposition in Bildkoordinaten im Befund nennen. "
            "Prüfe die vollständige Beschriftung am Original und unterscheide Besuchertext, überlagerte Fragmente und Bildhintergrund."
        ),
    }
