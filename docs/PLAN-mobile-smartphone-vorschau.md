# Interaktive Smartphone-Vorschau am Desktop

„Original mobil öffnen“ und „Vorschau mobil öffnen“ öffnen je einen eigenen Tab. Beide Aktionen verwenden im Admin und im Kundenportal
dieselbe Chromium-Geräteemulation. Die persönliche Beurteilung von Darstellung und Bediengefühl übernimmt der Auftraggeber.

## Darstellung und Bedienung

- Playwright öffnet die Zielseite im Chromium-Geräteprofil **Pixel 7**, Hochformat, mit 412 × 839 CSS-Pixeln, mobiler Browserkennung, Touch
  und einer Pixeldichte von 2,625.
- Jeder Tab hat ein eigenes Browserprofil. Original und generierte Website lassen sich gleichzeitig bedienen und vergleichen.
- Der Viewer passt die Bildgröße an den verfügbaren Platz an. Klick, Ziehen, Mausrad, Texteingabe und Zurück steuern die geöffnete Website.
- Chromium führt Layout, JavaScript und Navigation der Website aus. Das Profil emuliert die Webseite im mobilen Browser.
  Android-Systemoberfläche und Bildschirmtastatur sind außerhalb des Umfangs.

## Zugänge und Sitzungen

| Einstieg | Ziel |
|---|---|
| Original | Gespeicherte Originaladresse des Kunden |
| Veröffentlichte Vorschau | Vorschau des berechtigten Kunden über ein einmaliges Vorschauticket |
| Arbeitsvorschau | Aktueller Arbeitsstand über ein separates Ticket für berechtigte Reviewer oder Administratoren |

Der Viewer läuft auf dem Portal-Origin. Der Server prüft Kundenzuordnung, Freigabe und CSRF-Token. Die mobile Website erhält nur ihren
eigenen Vorschauzugang. Eine pro Tab erzeugte Kennung verbindet nach dem Neuladen wieder mit derselben Sitzung. Die Sitzung endet beim Klick
auf „Beenden“, nach 30 Sekunden ohne Verbindung oder nach zehn Minuten ohne Eingabe.

## Lokaler Betrieb

Im Verzeichnis `dashboard-base` startet `just local-up` das Dashboard. Chromium und Playwright sind bereits im Dashboard-Image enthalten.
Flask öffnet beim ersten Aufruf den Browser für den jeweiligen Tab. Chromium liefert die sichtbaren Bilder und erhält Eingaben über seine
DevTools-Verbindung. Für Webseitenzugriffe erlaubt der sitzungsgebundene Proxy öffentliche Webziele sowie bei einer Vorschau genau deren
lokalen HTTPS-Host.

Die Buttons stehen in der Website-Liste und Detailansicht des Admins, in der Demo-Vorbereitung und im Kundenportal bei der Website-Vorschau.
Für den lokalen Vergleich beide Tabs öffnen. Die Geräteemulation wird in dieser Version ausschließlich im lokalen Dashboard gestartet.
