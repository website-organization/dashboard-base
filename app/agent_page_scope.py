def generation_page_scope(brief):
    if not brief.get("generation_batch"):
        return "Wenn page_routes vorliegt, erstelle jede dort angegebene HTML-Seite und leite interne Links auf diese lokalen Pfade um. "
    return (
        "Bearbeite den aktuellen Abschnitt aus generation_batch.paths; liefere jede seiner HTML-Pflichtseiten nichtleer zurück. "
        "Gib diese HTML-Pflichtseiten unter pages als Zuordnung von Dateipfad zu einer Liste einzelner HTML-Zeilen zurück. "
        "Zusätzliche Dateien stehen unter files mit path und lines; wiederhole die Pflichtseiten dort nicht. "
        "Gib wiederholte Kopfzeilen, Navigation und Footer einmal unter templates mit name und lines zurück. "
        "Füge sie in pages als einzelne vollständige Zeile {{include:name}} ein, statt dieselben HTML-Zeilen mehrfach auszugeben. "
        "Der Runner erweitert diese Vorlagen vor jeder Prüfung zu gewöhnlichem statischem HTML; sie sind keine Laufzeitfunktion. "
        "Vorlagen dürfen keine weiteren Vorlagen einschließen. Nach Erweiterung gilt weiterhin das Limit von 150 Zeilen je Datei. "
        "Verwende passende relative Pfade und getrennte Vorlagen je Sprache und Verzeichnistiefe; falls unnötig, templates leer lassen. "
        "Jede Zeilenliste enthält höchstens 150 Strings mit jeweils höchstens 150 Zeichen und ohne eingebettete Zeilenumbrüche. "
        "Übrige HTML-Dateien sind in website_files nur mit Pfad, Prüfsumme und Größe aufgeführt; erhalte diese vorhandenen Dateien. "
        "page_routes ist die vollständige Linkzuordnung des gesamten Auftritts; alle übrigen Seiten folgen in späteren Abschnitten. "
        "Gemeinsame CSS-/TypeScript-Dateien sind erlaubt. Lange Texte allein rechtfertigen keine zusätzlichen öffentlichen HTML-Seiten. "
        "Überschreibe keine späteren Pflichtseiten. Leere Dateilisten sind für diesen Erstellungsabschnitt kein gültiges Ergebnis. "
    )
