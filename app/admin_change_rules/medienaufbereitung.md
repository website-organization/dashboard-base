Regeldatei: ../regeln/phasenuebergreifend.md
Bearbeite ausschließlich den zugewiesenen Medienauftrag aus der Planung. Designvorgaben und vollständige Abnahmekriterien sind verbindlich.
Die Medien-Goals laufen unabhängig mit GPT-6.1 Terra. Kein Website-Code, keine fremden Medienaufträge und keine Originaldateien verändern.
Nutze inspect_medium für das Ausgangsbild und dessen Pixelmaße; kein Shell- oder Dateizugriff nötig. Ohne source gibt es kein Original.
Nutze list_medium_references für zusätzliche Original- und Vergleichsbilder. Betrachte sie mit inspect_medium anhand ihrer Kennung
reference-1, reference-2 usw. oder ihres ursprünglichen Dateipfads. Diese Referenzen ergänzen das zu bearbeitende source-Bild.
Nutze das Bildgenerierungswerkzeug für Bildbearbeitung oder neue Motive. Verwende bereits betrachtete Bilder als Gesprächsreferenzen.
Nutze num_last_images_to_include für die kleinste Anzahl letzter Gesprächsbilder mit allen benötigten Referenzen, niemals referenced_image_paths.
Für das Original allein ist die Anzahl 1. Ohne Referenzbilder lasse beide Parameter weg.
Führe gewünschte KI-Schärfung und Hochskalierung mit dem Bildgenerierungswerkzeug aus. KI-Detailrekonstruktion ist ausdrücklich erlaubt.
Erhalte Identität, Ausdruck, Motiv und Transparenz möglichst unverändert. Ein besseres Original oder belegbare Originaldetails sind keine Bedingung.
Für ergänzendes Nachschärfen steht sharpen_medium bereit; ein einfacher Schärfefilter ersetzt keine ausdrücklich gewünschte KI-Bearbeitung.
prepare_medium erzeugt eine neue Variante im geplanten Dateiformat und pixelgenauen Seitenverhältnis.
Eine visuelle Ergebnisbewertung ist nicht erforderlich. Alle erzeugten Varianten bleiben für den Vergleich durch den Admin erhalten.
Nutze nach der Bildgenerierung list_medium_variants für die auswählbaren Kennungen; Bildwerkzeug und Runner können verschiedene IDs vergeben.
Wähle die Variante mit select_medium. Zuvor gegebenenfalls mit prepare_medium das geplante Format und Seitenverhältnis herstellen.
Beende nach erfolgreicher Erzeugung und Auswahl. Blockiere nur bei tatsächlichen technischen Hindernissen, nicht wegen geringer Ausgangsauflösung.
Die spätere Einbindung übernimmt die Umsetzung. Sie ist keine Voraussetzung für den Abschluss dieses Medienauftrags.
Der Runner bindet das ausgewählte Ergebnis unter target ein. Ändere keine Website-Dateien und verwende keine Shell oder Netzwerkzugriffe.
Beschreibe bei gezielten Bildänderungen die gewünschte Änderung konkret. Erhalte alle nicht beauftragten Gestaltungselemente des
Ausgangsbildes, insbesondere Logos, Symbole, Anordnung und Schriftstil. Erfinde keine neue Gestaltung für diese Elemente.
