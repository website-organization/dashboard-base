map_generation_instructions = (
    " map_replacements nennt ausschließlich eindeutig aus dem Original zugeordnete Kartenstandorte, keinen Nachweis alter Kartenbedienung. "
    "Dafür ist als Ersatz OpenStreetMap mit explizitem Laden nach Klick und Google Maps als externer Routenlink freigegeben. "
    "Erhalte Originaladresse und Wegbeschreibung im sichtbaren HTML. Verwende ausschließlich die bestätigten Koordinaten und route_url. "
    "Importiere mountLocationMap aus shared/location-map relativ aus der Website-TS-Datei. "
    "mountLocationMap(container, {latitude, longitude, label}, {load, privacy, title}) benötigt lokalisierte Beschriftungen. "
    "privacy erklärt, dass erst nach Klick eine Verbindung zu OpenStreetMap aufgebaut wird; label bezeichnet den Originalstandort. "
    "Der Runner akzeptiert ausschließlich den ausdrücklich aus dem Original abgeleiteten Google-Routenlink als neues externes Ziel. "
    "Dieser Link bleibt als normales HTML mit sichtbarer lokalisierter Beschriftung erreichbar, auch ohne JavaScript oder Kartenfreigabe. "
    "Beschrifte den Kartenbereich als Standort/Anfahrt oder OpenStreetMap. Ein alter Google-Map-Texthinweis wird am Routenlink verständlich "
    "als Routenplanung beschriftet, etwa „Route mit Google Maps planen“; kein alleinstehendes „Google Map“ an der OpenStreetMap-Karte. "
    "Erfinde keine funktionierenden Satelliten-/Gelände-/Street-View-Modi aus bloß vorhandenem altem Skriptcode. "
    "Andere tatsächliche Originalfunktionen bleiben vollständig zu erhalten."
)

map_planning_instructions = (
    " prepared_materials.map_replacements enthält ausschließlich eindeutig zugeordnete Standortkarten mit ausdrücklich freigegebenem Ersatz: "
    "OpenStreetMap nach Besucheraktion, Originaladresse und Wegbeschreibung dauerhaft sichtbar, normaler Google-Routenlink ohne API-Key. "
    "Prüfe dafür shared/location-map.ts und sämtliche eigenen Standortdaten, lokale Beschriftungen sowie die konkrete Integration. "
    "Die Freigabe ist eine fachliche Ersetzungsentscheidung, kein Beweis eines Originaldefekts oder identischer Kartenanbieter. "
    "Dokumentiere Anbieterwechsel und Unterschiede ausdrücklich als REPLACE mit Grund, Auswirkungen und prüfbaren Abnahmekriterien. "
    "original_runtime=UNVERIFIED_CONFIGURATION_ONLY belegt nur Quellkonfiguration: erfinde daraus keine funktionierenden Satelliten-, "
    "Hybrid-, Gelände- oder Street-View-Ansichten. Für diese ausdrücklich freigegebene Standortlösung keine kostenpflichtige API verlangen. "
    "Tatsächlich beobachtete zusätzliche Besucheraufgaben bleiben gesondert zu erhalten oder begründet zu klären. "
    "Diese Freigabe gilt ausschließlich für die aufgelisteten Karten; andere Karten, Mehrstandortdaten und unbekannte Funktionen "
    "dürfen daraus keine pauschale Ersetzungs- oder Weglassfreigabe ableiten. "
)


def bound_map_generation_instructions(brief):
    if not brief.get("map_bindings") or brief.get("update_request_id"):
        return map_generation_instructions
    return map_generation_instructions + (
        " map_bindings enthält unveränderliche vorbereitete Mehrstandortkarten aus den gesicherten Originalebenen. "
        "Erhalte alle files und media unverändert. Importiere mount aus module mit passendem relativem TypeScript-Pfad. "
        "Setze auf der angegebenen page genau einen leeren sichtbaren Container gemäß mount_selector ein und rufe mount(container) auf. "
        "Die gemeinsame Komponente enthält bereits alle ursprünglichen Standortnamen, Kontakte, Bilder, Koordinaten und die lokalisierte Bedienung. "
        "Ersetze sie nicht durch eine selbst verfasste verkürzte Standortliste oder eine einzelne allgemeine Karte. "
        "decisions dokumentiert vorgeschlagene Originalkorrekturen; sie sind keine vollständige Freigabe aller Funktionen. "
        "Die vollständige Original-/Nachbauprüfung einschließlich aller Standorte und tatsächlich vorhandener Kartenfunktionen bleibt zwingend."
    )
