from app.source_map_instructions import bound_map_generation_instructions


def catalog_generation_instructions(brief):
    maps = bound_map_generation_instructions(brief)
    if not brief.get("catalog_bindings") or brief.get("update_request_id"):
        return maps
    return maps + (
        " catalog_bindings enthält vorbereitete vollständige Original-Produktkataloge. "
        "Erhalte deren files und alle referenzierten Originalmedien unverändert; prepared-Metadaten ersetzen nur die wiederholte Quelltextausgabe. "
        "Importiere mount aus dem angegebenen module mit einem zur aufrufenden TypeScript-Datei passenden relativen Pfad. "
        "Füge auf der zugeordneten page genau einen leeren sichtbaren Container passend zu mount_selector ein und rufe mount(container) auf. "
        "Der Aufruf liefert eine Bereinigungsfunktion für den Fall einer späteren Entfernung. "
        "Die Datenmodule enthalten bereits alle Originalgruppen, Anwendungsfälle, Produktzuordnungen, Texte, Detailziele und vorbereiteten Bilder. "
        "Für diese gebundenen Katalogtexte gilt die dynamische Ausgabe der unveränderten Module als ausdrücklich vorgesehene Umsetzung. "
        "catalog_runtime_text_indices nennt ihre Originaltext-Indizes: Gib sie nicht noch einmal als doppelte statische Textliste aus. "
        "Die übrigen Originaltexte und Navigation bleiben direkt im HTML. Die Katalogseite benötigt nur ihren kanonischen Pflichtpfad. "
        "Schreibe diese Zuordnungen nicht neu und übernimm nicht die alte entfernte CMS-Abfrage. "
        "Gestalte die umgebende Website und binde den fertigen Katalog vollständig ein. "
        "Fehlende Zuordnungen und nicht ausgeführte Katalogfunktionen verhindern die Abnahme; Beschriftungen allein genügen nicht."
    )
