from app.source_catalog_instructions import catalog_generation_instructions


def source_generation_instructions(brief):
    instructions = catalog_generation_instructions(brief)
    if any(page.get("embedded_maps") for page in brief.get("original_website", {}).get("pages", [])):
        instructions += (
            " embedded_maps enthält gesicherte Originalkarten mit allen Datenebenen, Standortobjekten, Koordinaten und Kontaktinformationen. "
            "Erhalte die exakte Original-iframe-URL aus frame_url samt Besucherfunktionen; keine allgemeine Einzelstandortkarte einsetzen. "
            "Übernimm keine Bearbeitungs-, Verwaltungs- oder API-Zugänge aus der öffentlichen Konfiguration in eigene Funktionen. "
            "Die Karte erst nach einer beschrifteten Aktivierung laden; ihr Rahmen muss auf Desktop und Mobil bedienbar sein. "
            "Standorte, Popupinformationen, Suche, Verschieben, Zoom, Ebenen und vorhandene Vollbildbedienung dürfen nicht ersatzlos fehlen. "
        )
    return instructions
