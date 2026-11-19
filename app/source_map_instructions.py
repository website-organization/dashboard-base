map_generation_instructions = (
    " map_replacements nennt ausschließlich eindeutig aus dem Original zugeordnete Kartenstandorte, keinen Nachweis alter Kartenbedienung. "
    "Dafür ist als Ersatz OpenStreetMap mit explizitem Laden nach Klick und Google Maps als externer Routenlink freigegeben. "
    "Erhalte Originaladresse und Wegbeschreibung im sichtbaren HTML. Verwende ausschließlich die bestätigten Koordinaten und route_url. "
    "Importiere mountLocationMap aus shared/location-map relativ aus der Website-TS-Datei. "
    "mountLocationMap(container, {latitude, longitude, label}, {load, privacy, title}) benötigt lokalisierte Beschriftungen. "
    "privacy erklärt, dass erst nach Klick eine Verbindung zu OpenStreetMap aufgebaut wird; label bezeichnet den Originalstandort. "
    "Der Runner akzeptiert ausschließlich den ausdrücklich aus dem Original abgeleiteten Google-Routenlink als neues externes Ziel. "
    "Dieser Link bleibt als normales HTML mit sichtbarer lokalisierter Beschriftung erreichbar, auch ohne JavaScript oder Kartenfreigabe. "
    "Beschrifte den Kartenbereich als Standort/Anfahrt oder OpenStreetMap. Ordne einen alten Google-Map-Texthinweis dem Google-Routenlink zu. "
    "Erfinde keine funktionierenden Satelliten-/Gelände-/Street-View-Modi aus bloß vorhandenem altem Skriptcode. "
    "Andere tatsächliche Originalfunktionen bleiben vollständig zu erhalten."
)
