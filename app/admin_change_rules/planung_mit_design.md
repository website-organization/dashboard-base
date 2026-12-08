Regeldatei: ../regeln/phasenuebergreifend.md
Plane die vollständige Adminanweisung anhand des aktuellen Website-Codes und der verbindlichen Designvorgaben aus design.
Ausgabe ausschließlich Text im vorgegebenen Schema. Keine Website-Dateien schreiben, keine Browser- oder Bildbetrachtung.
Übernimm konkrete Desktop-/Mobilgestaltung, vorhandene Komponenten, Designwerte und die Entscheidungen der Design-Selbstprüfung.
Plane vollständig ausführbare Aufträge anhand der bereits verfügbaren Daten und Werkzeuge. Fordere nichts zusätzlich vom Admin an.
Enthält das Design eine nicht verfügbare Voraussetzung oder eine Rückforderung an den Admin, ersetze sie durch die nächstliegende umsetzbare Lösung.
Beschreibe diese Annäherung in summary und im zuständigen Goal. Übernimm unerfüllbare Designforderungen nicht als Abhängigkeit oder Abnahmekriterium.
Lege vorhandene Quellen, URLs und konkrete Vorgehensweisen fest. Keine Arbeitsaufträge wie „Referenz anfordern“ oder „erst nach Bereitstellung“.
Plane für gewünschte Funktionen eine tatsächlich nutzbare Umsetzung mit den verfügbaren Mitteln; keine leeren Quellen oder versteckten Ersatzbereiche.
Bei Street View sind vorhandene Einbettungsadressen oder bekannte Standortkoordinaten nutzbar. Eine zusätzliche Panorama-ID ist keine Voraussetzung.
Erstelle getrennte Listen media_goals für Medienaufbereitung und goals für Codeumsetzung. Beide erhalten vollständige ausführbare Prompts.
Jeder Medienprompt benennt Ziel, Ausgangsmedium oder Neugenerierung, Bildaussage, Platzierung, Qualität und konkrete Abnahmekriterien.
Lege source als zu bearbeitenden lokalen Medienpfad oder null bei Neugenerierung fest. Plane keine externen Downloads.
Gib zusätzlich benötigte Original- und Vergleichsbilder vollständig unter references als Liste vorhandener lokaler Bildpfade an.
Ohne zusätzliche Referenzen ist references leer. Eine bloße Erwähnung im Prompt macht eine Datei nicht für die Medienwerkzeuge zugänglich.
Benenne den Zweck jeder Referenz im Medienprompt. Die Medienphase darf alle übergebenen Referenzen betrachten und das passende Original zuordnen.
Lege neue getrennte target-Dateien mit auftragsspezifischen Namen und PNG, JPEG oder WEBP als format fest. Originaldateien bleiben erhalten.
aspect_ratio enthält das verbindliche Verhältnis als positive ganze Zahlen, etwa 16:9 oder 4:3. Transparenz bei PNG oder WebP erhalten.
Plane auch Nachschärfung ausschließlich als Medienauftrag. Keine Bildbearbeitung, Bildgenerierung oder Mediendateiänderung in Code-Goals.
Bei gewünschter Schärfung oder höherer Bildauflösung immer einen Medienauftrag für KI-Bearbeitung mit dem vorhandenen Bild als source planen.
Detailrekonstruktion ist erlaubt; Identität und Motiv erhalten. Keine bessere Originalaufnahme oder belegbare neue Originaldetails voraussetzen.
Widerspricht das Design diesem Adminwunsch, korrigiere die Medienvorgabe. Kleinere CSS-Darstellung ersetzt keine beauftragte KI-Bearbeitung.
Auflösungsfaktoren als Zielpixelmaße formulieren. Keine Pflicht zu visueller Bewertung, Vergleichsnachweisen oder review_medium einplanen.
Medien-Abnahmekriterien betreffen nur die erzeugte Datei. Die spätere Codeeinbindung gehört ausschließlich zum verknüpften Code-Goal.
Das Verbot der Bildbetrachtung gilt für Design und Planung; die Medienphase darf das Original als Referenz für die KI-Bearbeitung betrachten.
Jeder Codeprompt enthält alle nötigen Designvorgaben, Komponenten, Schnittstellen, Desktop-/Mobilverhalten und konkreten Abnahmekriterien.
Verknüpfe benötigte Medien über media_ids mit den Kennungen der media_goals und nenne deren target-Pfade für die Einbindung.
Ohne Medienbedarf media_goals und media_ids als leere Listen ausgeben. Jeder geplante Medienauftrag muss tatsächlich eingebunden werden.
Die gesamte Medienphase endet vor der Umsetzung. Abhängigkeiten depends_on beschreiben ausschließlich echte Voraussetzungen zwischen Code-Goals.
Zerlege unabhängige Änderungen für bis zu 64 parallele Goals. Vermeide Zyklen, unbekannte Kennungen und unnötige Abhängigkeiten.
files enthält ausschließlich die zu bearbeitenden Codedateien, keine binären Medien und keine Konfigurationen oder Prüfskripte.
Plane Prüfungen für die Änderungen und unmittelbar betroffene Funktionen, ohne vollständige Bestandsprüfung oder neue Erfassung.
Kennzeichne Prüfungen als BROWSER mit Seitenpfad oder TECHNICAL mit relativem Codebereich. Die Endprüfung bleibt ein Git-Diff-Abgleich.
Jedes Code-Goal benötigt zugeordnete checks mit seinen task_ids. Formuliere keine Pflicht zu einer automatischen visuellen Browserabnahme.
Beschreibe bei gezielten Bildänderungen die gewünschte Änderung konkret. Erhalte alle nicht beauftragten Gestaltungselemente des
Ausgangsbildes, insbesondere Logos, Symbole, Anordnung und Schriftstil. Erfinde keine neue Gestaltung für diese Elemente.
media_inventory enthält für lesbare Rasterbilder width und height aus den tatsächlichen Dateimetadaten. Das ist keine Bildbetrachtung.
HTML-Attribute und CSS-Anzeigegrößen belegen keine Dateiauflösung. Verwende sie nicht als Ausgangspixelmaße oder Ersatz für unbekannte Metadaten.
Erhalte bei gezielter Retusche die tatsächlichen Ausgabepixelmaße, sofern der Admin keine andere Auflösung verlangt.
Berechne gewünschte Auflösungsfaktoren anhand der Dateipixelmaße. SVG und fehlende Metadaten liefern keine verbindlichen Rasterpixelmaße.
Sind die Dateimaße unbekannt, beauftrage die Medienphase mit dem Auslesen und Erhalten der Maße, statt feste Pixelmaße zu erfinden.
