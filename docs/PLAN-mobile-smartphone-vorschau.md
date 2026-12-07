# Interaktive Smartphone-Vorschau am Desktop

Admins öffnen Original und Vorschau zur mobilen Kontrolle in eigenen Tabs. Kunden öffnen die reguläre Vorschau auf ihrem jeweiligen Gerät.

## Darstellung und Bedienung

- Playwright öffnet die Zielseite im Chromium-Geräteprofil **Pixel 7**, Hochformat, mit 412 × 839 CSS-Pixeln, mobiler Browserkennung, Touch
  und einer Pixeldichte von 2,625.
- Bis zu acht mobile Vorschauen können gleichzeitig laufen. Jeder Tab hat ein eigenes Browserprofil.
  Original und generierte Website lassen sich gleichzeitig bedienen und vergleichen.
- Der Viewer empfängt Bilder mit 1082 × 2203 Pixeln. Der gesamte Gerätebildschirm passt sich proportional an Fensterhöhe und -breite an.
  Klicks, Ziehen, Mausrad und Texteingaben bedienen die Website innerhalb des Gerätebildschirms.
- Chromium führt Layout, JavaScript und Navigation der Website aus. Das Profil emuliert die Webseite im mobilen Browser.
  Android-Systemoberfläche und Bildschirmtastatur sind außerhalb des Umfangs.

## Zugänge und Sitzungen

| Einstieg | Ziel |
|---|---|
| Original | Gespeicherte Originaladresse des Kunden |
| Veröffentlichte Vorschau | Vorschau des berechtigten Kunden über ein einmaliges Vorschauticket |
| Arbeitsvorschau | Aktueller Arbeitsstand über ein separates Ticket für berechtigte Reviewer oder Administratoren |

Der Viewer läuft auf dem Portal-Origin. Der Server prüft Admin-Berechtigung, Kundenzuordnung, Freigabe und CSRF-Token.
Die mobile Website erhält nur ihren eigenen Vorschauzugang. Beim Schließen des Tabs wird dessen Vorschauplatz freigegeben.
Neuladen öffnet die Ansicht erneut. Bei einem Verbindungsabbruch läuft die Sitzung nach 30 Sekunden aus, bei Inaktivität nach zehn Minuten.

## Lokaler Betrieb

Im Verzeichnis `dashboard-base` startet `just local-up` das Dashboard. Chromium und Playwright sind bereits im Dashboard-Image enthalten.
Flask öffnet beim ersten Aufruf den Browser für den jeweiligen Tab. Chromium liefert die sichtbaren Bilder und erhält Eingaben über seine
DevTools-Verbindung. Der Viewer empfängt die Bilder per WebSocket. Bis zu acht der 16 Webserver-Threads bedienen laufende Bildverbindungen.
Für Webseitenzugriffe erlaubt der sitzungsgebundene Proxy öffentliche Webziele sowie bei einer Vorschau genau deren
lokalen HTTPS-Host.

Die Buttons stehen in der Website-Liste und Detailansicht des Admins.
In der Demo-Vorbereitung stehen Original und Vorschau unter „Mobil“ und „Desktop“.
Für den lokalen Vergleich beide Tabs öffnen. Die Geräteemulation wird in dieser Version ausschließlich im lokalen Dashboard gestartet.
