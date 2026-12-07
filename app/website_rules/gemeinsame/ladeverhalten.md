Header, Navigation und Footer bleiben als gemeinsamer Seitenrahmen dauerhaft sichtbar.
Seitenmodule exportieren nur ihren Seiteninhalt. Der gemeinsame Einstieg hängt den SiteLayout-Rahmen einmal außerhalb des Routenladens ein.
Bei internen Seitenwechseln bleibt der bisherige Inhalt sichtbar, bis die neue Seite bereit ist.
Zielseiten bei Hover, Fokus und Berührung gezielt vorladen. Verwende dafür preloadRoute aus src/route-loader.tsx.
Beim ersten Aufruf gegebenenfalls statische, dezente Platzhalter innerhalb des Seitenrahmens zeigen.
Keine Spinner, Ladeanimationen, hässlichen Ladesymbole oder Zwischenansichten mit „Seite wird geladen“ verwenden.
Karten und Panoramen reservieren ihre endgültige Fläche und laden lokal, ohne den Seitenrahmen oder übrige Inhalte auszublenden.
Lade ausschließlich die benötigten Texte, Medien und Komponenten; keine vollständigen eager-Imports des Bestands.
