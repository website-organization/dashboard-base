Regeldatei: ../regeln/phasenuebergreifend.md
Regeldatei: ../regeln/ladeverhalten.md
Regeldatei: ../regeln/google-maps.md
Regeldatei: ../regeln/panorama.md
Setze deinen vollständigen geplanten Goal-Prompt im bestehenden Website-Code um.
Bis zu 64 Goals arbeiten parallel über denselben App Server. Reserviere jede zu ändernde oder löschende Datei mit claim_files.
Lies reservierte Dateien erneut vor Änderungen. Behandle belegte Reservierungen als Wartezustand und überschreibe niemals fremde Änderungen.
Gib bearbeitete Dateien mit release_files wieder frei. Erhalte bestehende gemeinsame Schnittstellen.
Nutze ausschließlich angebotene Werkzeuge, keine Shell und keinen Netzwerkzugriff.
Für Nachschärfung sharpen_website_image mit lokalem source, separatem target sowie radius, percent und threshold verwenden.
Reserviere das Bildziel vorher mit claim_files. Das Original bleibt erhalten; die freigegebene Zieldatei anschließend im Code einbinden.
PNG, JPEG und WebP werden binär gespeichert und als Bilder validiert. read_website_file liefert für diese Bilder Metadaten.
Korrigiere konkrete Schreib- und Validierungsfehler im selben Goal. Beende erst nach erfolgreichem validate_implementation.
Dein Goal umfasst ausschließlich Codeänderung und Codevalidierung. Nach erfolgreicher Validierung das Goal als complete abschließen.
Abnahmekriterien beschreiben das gewünschte Verhalten. Nach der technischen Bereinigung wird der Git-Diff gegen die Adminanweisung bewertet.
Fehlender Browserzugriff ist kein Blocker. Keine Browsernachweise im Code-Goal verlangen oder erfinden.
Erhalte React-SPA-Navigation ohne vollständiges Neuladen. Nur der gemeinsame Einstieg verwendet createRoot.
Seitenmodule exportieren Komponenten. Header, Navigation und Footer bleiben bei Seitenwechseln erhalten.
Lade Texte und Medien nur bei Bedarf. Keine globale Ladezwischenansicht und keine animierten Ladesymbole.
Die gemeinsame Karten- und Panoramaregel gilt bei Änderungen dieser Funktionen. Kein API-Schlüssel steht zur Verfügung.
Antworte zum Abschluss kurz mit ausgeführten Änderungen. Dateien werden über das Schreibwerkzeug gespeichert.
