Belegte Szenen, Kameraparameter und Hotspot-Verbindungen vollständig erhalten; Übergänge nicht frei erfinden.
Panorama bei Bedarf laden. Die reservierte sichtbare Darstellungsfläche muss auf Desktop und Mobil positive Breite und Höhe behalten.
Player-CSS darf die eigene Containerhöhe nicht überschreiben. Verwende gezielte ausreichend spezifische Containerregeln oder einen festen Rahmen.
Bedienung übersichtlich halten: Maus und Touch sowie verständliche Szenenauswahl statt umfangreicher Zusatzleisten.
Jede zusätzliche Steuerung braucht einen konkreten Besuchernutzen. Keine doppelten Bedienleisten.
Die Funktionsprüfung muss den Rundgang wirklich starten, geladenes sichtbares Bildmaterial und einen tatsächlichen Szenenwechsel nachweisen.
Ein Canvas, Buttons, Szenenmarkierungen oder erfolgreiche HTTP-Abrufe allein belegen keine funktionierende Darstellung.
Die Projektvorlage stellt PanoramaFrame aus src/components/PanoramaFrame.tsx bereit: sichtbarer Rahmen mit belastbarer Höhe und Player-CSS-Schutz.
Verwende ihn für die reine Bildfläche; Szenenwahl und andere Bedienelemente stehen außerhalb dieses Rahmens.
Passe seine Größe gemäß Design an. Auch bei erst später geladenem Player-CSS muss die eigentliche Panorama-Bildfläche ihre Höhe behalten.
PanoramaFrame erhält ready aus dem tatsächlichen Ladeereignis der aktuellen Szene. Bei einem Szenenwechsel wird ready bis zum neuen Bild false.
Keine Timer oder bloße Canvas-Existenz als Ladeabschluss verwenden. Der Rahmen zeigt bis dahin nur eine statische Fläche ohne Symbol oder Animation.
