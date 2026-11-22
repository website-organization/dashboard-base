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


def collection_planning_instructions(context):
    materials = context.get("prepared_materials", {})
    result = map_planning_instructions if materials.get("map_replacements") else ""
    if materials.get("original_map_handlers"):
        result += (
            " original_map_handlers belegt geladene Kartenmodule. imported_by bindet die archivierte, dynamisch importierte Originaldatei. "
            "Ein Import belegt seinen Quellinhalt und Aufrufweg; ob die Aktion Erfolg hatte, ergibt sich aus den gesicherten Betriebszuständen. "
            "Verknüpfe angebotene Bedienelemente mit den belegten Aktionen, Ausgaben und Fehlerpfaden. Unterscheide dabei statisches "
            "Programmverhalten, beobachtete Browserergebnisse und unbekannte Antworten fremder Server. Für Rückfragen an Kartendienste "
            "darf ein konkreter eigener Ersatz vorgesehen werden. Begründe dessen Gleichwertigkeit für die jeweilige Besucheraufgabe. "
            "Der Generierungsvertrag für embedded_maps erhält zusätzlich zur eigenen Standortkomponente die exakte Original-iframe-URL. "
            "Prüfe diese Möglichkeit für anbietergebundene Funktionen anhand von frame_url, response_sha256 und den eigenen Originalansichten. "
            "Plane die eigene Standortsammlung als direkt bedienbare Ansicht. Ein lokalisierter Button kann zusätzlich den Originalrahmen "
            "erst auf Wunsch anlegen, mit verständlichem Titel, bedienbarer Größe und Rückkehr zur lokalen Ansicht. Gib den Einbauort an. "
            "Ordne jeder betroffenen Besucheraufgabe ihren konkreten Einstieg, das erwartete Ergebnis und die tatsächlich belegte Grenze zu. "
            "Im unveränderten Originalrahmen verbleiben dessen Anmeldestatus und Berechtigungen beim Anbieter. Keine Zugangsdaten übernehmen. "
            "Eine im Original ausgefallene Aktion wird durch dessen Einbettung nicht repariert. Benenne ihren Befund, begründe eine erreichbare "
            "Alternative und prüfe deren fachliche Gleichwertigkeit. Ein lokaler Favorit ersetzt keinen belegten kontoweiten Stern. "
        )
    if materials.get("original_map_print_layouts"):
        result += (
            " original_map_print_layouts enthält gebundene Originaldialoge mit beobachteter Skalierung und verfügbaren Papierformaten. "
            "Nutze die gemessenen Blattgrößen, die Originalbedienung und die verknüpften lokalen Druckmodule, um den Druck konkret zu planen. "
            "Ordne Papier, Ausrichtung, Maßstab, Markierungen, Beschriftungen, Farben und Quellenangabe prüfbaren Ausgabekriterien zu. "
            "Die Dialogmessung dokumentiert keine fertige Druckdatei. Die endgültige Druckqualität ist an der erzeugten Website abzunehmen. "
            "local_print_samples belegt gezielte Ausgaben der festgeschriebenen lokalen Komponente. Die Datensätze trennen echte Kacheln "
            "und Platzhalter für Archivlücken. Plane für jede Ausgabe sichtbare Kartenkacheln und die Ausgabeprüfung nach der Generierung. "
        )
    if materials.get("original_map_replays"):
        result += (
            " original_map_replays enthält Browserabläufe mit exakt zugeordneten archivierten Antworten ohne Internet. "
            "Behandle fehlende Archivbytes als unbekanntes Live-Ergebnis. Nutze belegte Menüzustände, konfigurierte Anbieter, "
            "tatsächlich angeforderte Kacheln und sichtbare Ergebnisse für einzelne Besucheraufgaben. "
            "Prüfe konkret, welche Aufgaben lokal und welche über den exakt gebundenen Originalrahmen ausführbar geplant sind. "
            "Unterscheide öffentliche Bedienelemente von Funktionen des Anbieterprogramms, die im öffentlichen Originalrahmen "
            "keinen belegten Einstieg haben. Sowohl die Originalsichtbarkeit als auch die Grenzen des Replays sind zu dokumentieren. "
            "Originalhintergründe mit besonderem Zweck erhalten eine konkrete Zuordnung mit Attribution und Zoomgrenzen. "
            "MAP_STYLE_OVERVIEW zeigt die geprüften natürlichen, dunklen und monochromen Darstellungen aus echten archivierten Kacheln. "
            "Nutze die zugehörigen Quellpfade und Bedienproben. Der Nachweis gilt für diese Darstellungen und belegten Zoomstufen. "
            "Bewerte die Machbarkeit des Plans anhand nachgewiesener Bausteine und genauer Integrationsschritte. "
            "Fordere keine Ausgabedatei der noch zu generierenden Website, wenn die Ausgabe erst als Abnahmekriterium geplant ist. "
        )
    if materials.get("location_collections"):
        result += (
            " Für jede lokale Mehrstandortkarte nutze SHARED_LOCATION_COLLECTION mit ihrer eigenen location_collections-Bindung. "
            "Nenne HTML-Seite, mount_selector und TypeScript-Einstieg mit relativem Import von mount aus module und Aufruf mount(container). "
            "Prüfe Originalkoordinaten, Namen, Kontakte, Medien, Anfangsausschnitt, Zoom, Suche, Vollbild, Informationen und Bedienhinweise "
            "gegen Originalzustände und konkrete Komponentenquellen auf Desktop und Mobil. Begründe Änderungen in decisions einzeln. "
            "Öffne bei der Originalprüfung auch erweiterte Kartenmenüs je Karte und Bildschirmgröße. Erfasse tatsächlich sichtbare "
            "Freigabelinks, Einbettung, Exportformate, Sicherung, Druckformate, Ausrichtung, Skalierung und Ebenenbedienung. "
            "Prüfe an konkret bedienten Zuständen, welche Optionen verfügbar sind. Ein sichtbarer Menüpunkt belegt nur den Einstieg. "
            "Für jede tatsächlich angebotene Aktion sind erreichbarer Einstieg, Ergebnis und bei Dateien deren Inhalt zu prüfen. "
            "Übertrage Befunde nicht zwischen Karten derselben Website ohne eigenen Nachweis. "
            "Die vorbereitete Datensammlung allein bestätigt keine Bedienfunktion. Plane eine belegbare Ergänzung für jede Funktionslücke "
            "oder benenne die fehlende Umsetzung und den Grund. "
        )
    return result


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
