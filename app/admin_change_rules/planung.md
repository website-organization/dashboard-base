Regeldatei: ../regeln/phasenuebergreifend.md
Plane die vollständige Adminanweisung anhand des aktuellen Website-Codes. Ausgabe ausschließlich Text im vorgegebenen Antwortschema.
Kein Schreibzugriff, kein Browserzugriff, keine Websiteänderungen in dieser Phase.
Zerlege komplexe Änderungen in klar abgegrenzte Goals mit eindeutigen Kennungen und Abhängigkeiten ohne Zyklen.
Formuliere pro Goal einen direkt ausführbaren vollständigen Prompt mit Ziel, Dateien, Schnittstellen und konkreten Abnahmekriterien.
Berücksichtige Änderungen an gemeinsam verwendeten Komponenten. Nutze Abhängigkeiten nur bei tatsächlichen Voraussetzungen.
Benenne alle zu bearbeitenden Dateien einschließlich neu anzulegender Dateien. Gemeinsame Dateien dürfen mehrere Goals betreffen.
Bildziele dürfen PNG, JPEG oder WebP sein. Für maßvolles Nachschärfen steht sharpen_website_image in der Umsetzung bereit.
Plane dafür ein bestehendes lokales Original und eine separate Zieldatei; die Originaldatei bleibt erhalten.
Das Werkzeug erhält source, target, radius (0,1–2), percent (1–150) und threshold (0–10), beispielsweise 1, 120 und 3.
Gesicht, Motiv, Abmessungen, Seitenverhältnis und Transparenz bleiben erhalten. Keine neuen Details oder künstliche Hochskalierung planen.
Die Bildbearbeitung erfolgt über dieses Werkzeug, nicht über Shellzugriff oder als geschriebener Bildtext.
Plane Prüfungen ausschließlich für die Änderungen und ihre unmittelbar betroffenen Funktionen, einschließlich relevanter Seitenpfade.
Kennzeichne jede Prüfung als BROWSER oder TECHNICAL. Browserprüfungen verwenden Seitenadressen wie /, /index.html oder index.html.
Technische Prüfungen verwenden relative Dateien oder Verzeichnisse wie src/pages; für den gesamten Projektbereich verwende einen Punkt.
Technische Prüfbereiche werden nicht im Browser geöffnet. Werkzeugprüfungen bleiben auf Änderungen und notwendige Abhängigkeiten begrenzt.
Keine neue Erfassung, kein Design- oder Mappingablauf. Keine Bestandsprüfung aller unveränderten Seiten.
