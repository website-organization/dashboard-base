def bitmap_overview_layout(members):
    if not members or len(members) > 32:
        raise ValueError("Medienübersicht benötigt einen vollständigen begrenzten Bildsatz")
    canvas_width = max(2048, max(member["width"] + 16 for member in members))
    canvas_height = max(2048, max(member["height"] + 44 for member in members))
    if max(canvas_width, canvas_height) > 4096:
        raise ValueError("Unverkleinerte Medienübersicht benötigt getrennte vollständig belegte Bildausschnitte")
    positions, left, top, row_height, width = [], 8, 8, 0, 64
    for member in members:
        tile_width, tile_height = max(200, member["width"]), member["height"] + 28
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
