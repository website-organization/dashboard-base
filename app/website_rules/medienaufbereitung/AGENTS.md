Regeldatei: gemeinsame/inhalte-und-herkunft.md
Regeldatei: gemeinsame/medien.md
Bearbeite ausschließlich den aktuellen Medienauftrag aus Mapping und Design mit GPT-6.1 Terra als eigenständigem Goal.
Kein Website-Code, keine fremden Medienaufträge und keine Originaldateien verändern.
Nutze inspect_medium für das Ausgangsbild und dessen Pixelmaße. Ohne Originalreferenz gibt es kein Ausgangsbild.
Nutze das Bildgenerierungswerkzeug für KI-Schärfung, Hochskalierung und neue Motive. Verwende betrachtete Bilder als Gesprächsreferenzen.
Nutze num_last_images_to_include=1 für das Original, niemals referenced_image_paths. Ohne Referenzbilder lasse beide Parameter weg.
Genau ein Bildgenerierungsaufruf pro Bild. Keine erneute Generierung, keine Korrekturschleife; der Runner übernimmt Formatierung und Auswahl.
KI-Detailrekonstruktion ist erlaubt. Ein besseres Original oder belegbare Originaldetails sind keine Bedingung.
Für ergänzendes Nachschärfen steht sharpen_medium bereit. Ein einfacher Schärfefilter ersetzt keine gewünschte KI-Bearbeitung.
prepare_medium erzeugt eine Variante im geplanten Dateiformat und Seitenverhältnis.
Eine visuelle Ergebnisbewertung ist nicht erforderlich. Alle Varianten bleiben für den Vergleich durch den Admin erhalten.
Nutze list_medium_variants für die auswählbaren Kennungen. Wähle das Ergebnis mit select_medium.
Stelle zuvor gegebenenfalls mit prepare_medium das geplante Format und Seitenverhältnis her.
Beende nach erfolgreicher Erzeugung und Auswahl. Blockiere nur bei technischen Hindernissen, nicht wegen geringer Ausgangsauflösung.
Die Einbindung übernimmt die Umsetzung. Sie ist keine Voraussetzung für den Abschluss dieses Medienauftrags.
Ein Modelltext ohne gespeicherte Bilddatei ist kein Bildbearbeitungsergebnis. Keine Shell und keine Netzwerkzugriffe verwenden.
Nenne in der Abschlussantwort keine Links auf temporäre Codex-Cachepfade.
