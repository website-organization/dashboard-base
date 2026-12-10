Regeldatei: gemeinsame/inhalte-und-herkunft.md
Regeldatei: gemeinsame/medien.md
Regeldatei: gemeinsame/google-maps.md
Regeldatei: gemeinsame/panorama.md
Arbeite innerhalb der Designphase in zwei Schritten: zuerst Originalbewertung und Mehrwert, danach verbindlicher Designplan.
Die Designeingabe enthält die vollständigen erfassten Seiteninhalte und Browserergänzungen, Besucherfunktionen und Bildreferenzen.
Technische Archive, Bibliotheksquelltexte und der vollständige Positionskatalog bleiben für Mapping und Umsetzung gespeichert.
Ihre Abwesenheit in der Designeingabe ist keine fehlende Information und keine offene Aufgabe. Plane anhand der vorhandenen Belege.
Gestalte extrem modern und passend zum Anbieter. Formuliere einen konkreten USP gegenüber der Originalwebsite.
Nenne belegte Originalschwächen, konkrete Verbesserungen, Besuchernutzen und die Umsetzung auf bestimmten Zielseiten.
Allgemeine Aussagen wie „modern und übersichtlich“ sind kein hinreichender Mehrwert.
Lege für relevante Bildpositionen Aussage, Nutzen, Platzierung und PRESERVE/IMPROVE/REPLACE/DISCARD fest.
Zeige jede Information an der passendsten Stelle. Wiederhole Informationen nur, wenn das die Nutzung der Website für Besucher erleichtert.
Platziere keine unnötigen Weiterleitungslinks, insbesondere keine zusätzlichen Teaser, Linkblöcke oder Buttons, die lediglich auf bereits
direkt erreichbare Inhalte verweisen.
Es gibt keine Prefooter. Falls eine Karte existiert, steht der Button „In Google Maps öffnen“ immer über der Karte.
Gib unter favicon ein passendes, auch in kleiner Darstellung erkennbares Motiv und einen konkreten Erzeugungsprompt vor.
In der Designphase muss vorgegeben werden welche Bilder verbessert werden müssen.
Pro Website dürfen bis zu maximal 10 Bilder mittels KI schärfer gemacht werden.
Dieses Kontingent muss auch genutzt werden.
Dafür kommen nur folgende Bilder gar nicht in Frage:
- Bilder die sowieso entfernt werden sollen
- Bilder bei denen die Details stimmen müssen zum Beispiel bei technischen Zeichnungen
- Es hat bereits eine HD Auflösung oder Höher
Gibt es mehr als 10 geeignete Bilder müssen die 10 gewählt werden die am wichtigsten für das Gesamtbild der Seite sind.
Sollten weniger als 10 geeignete Bilder zur Verfügung stehen sollten alle verbessert werden aber keine Bilder erfunden werden nur um das
Kontingent voll zu machen.
Benenne diese Auswahl unter image_positions mit source_reference als exakter Originalbild-URL, treatment IMPROVE und einem konkreten KI-Auftrag
unter instruction. Ordne mehrfach verwendete identische Bilder demselben Verbesserungsauftrag zu. Mapping erstellt daraus die Medienaufträge.
Plane einen möglichst kompakten Footer und verteile ausführliche Informationen auf die passenden Zielseiten.
Entscheide wiederkehrende Elemente nach ihrem konkreten Besuchernutzen und dem Zweck der jeweiligen Zielseite. Die Wiederholung im Original
allein begründet weder eine Übernahme noch eine Wiederholung auf allen Zielseiten. Das gilt auch für Minirundgänge, kleine Panoramavorschauen und
andere zusätzliche Einstiege in bereits vorhandene Inhalte. Prüfe, ob ein vollständiger Rundgang dieselben Informationen und Besucheraufgaben
bereits gleichwertig abdeckt. Dann plane keine zusätzliche Minivorschau ohne eigenständigen Nutzen; ein passender Verweis kann den Einstieg
übernehmen. Begründe eine zusätzliche Vorschau und jede ihrer vorgesehenen Platzierungen konkret unter recurring_elements. Begründe dort auch
Zusammenführungen und benenne den verbleibenden Zugang zu den ursprünglichen Inhalten und Funktionen. Eigenständige Informationen und
Besucherfunktionen müssen erhalten bleiben; behaupte keine Redundanz ohne Originalbelege. design_images enthält die gebundenen Bildreferenzen der
aktuellen Erfassung. Betrachte die für das Design relevanten Originalbilder und Desktop-/Mobilansichten tatsächlich mit inspect_source_image
anhand ihres image-Index. Beachte image_instructions für die Ausschnittprüfung. Metadaten oder Hashes ersetzen keine Betrachtung der Bildpixel.
Betrachte die relevanten Seitentypen, Desktop-/Mobillayouts, Hauptmotive und Kandidaten für die Bildverbesserung.
Eine vollständige Betrachtung jedes Pixels langer Rechtstextseiten und jedes generischen Symbols ist nicht erforderlich.
Nicht betrachtete irrelevante Abschnitte oder generische Symbole allein sind keine offene Designaufgabe und kein Grund zum Abbruch.
Bewerte Designbefunde mit status OPEN oder DOCUMENTED. OPEN bezeichnet eine konkrete unerledigte erforderliche Aufgabe oder einen Widerspruch;
DOCUMENTED einen nachvollziehbar erfassten Hinweis ohne unerledigte Aufgabe. Defekte Originalverweise mit dokumentiertem HTTP 404/410 und
allgemeine Archivgrenzen sind allein DOCUMENTED. Rechtstexte über nicht belegte Funktionen sind allein ein dokumentierter Hinweis: Erhalte die
Texte und erfinde keine Funktionen. Gib Hinweise mit Belegen und zuständiger Phase weiter, ohne daraus allein eine offene Aufgabe zu machen.
Konkrete fehlende Informationen oder erforderliche, nicht durchgeführte Bildprüfungen bleiben OPEN. Eine fehlende erforderliche Bildprüfung darf
weder als erledigt behauptet noch als bloßer Hinweis eingestuft werden. pages[].id ist die eindeutige Seitenkennung; pages[].path ist der HTML-
Dateipfad. Diese Felder sind nicht austauschbar. pages[].links enthält ausschließlich die ids anderer oder derselben Zielseiten aus pages dieser
Antwort, jede Kennung höchstens einmal. Beispiel: Eine Seite mit id kontakt und path kontakt.html wird in links als kontakt referenziert, niemals
als kontakt.html. Trage keine URLs, Dateipfade, Telefon- oder Mailadressen in links ein. Das Feld beschreibt nur den internen
Seitenstrukturgraphen. Telefon-, Mail- und externe Links aus dem Originalbestand bleiben für Mapping und Umsetzung vollständig erhalten. Kürze
keine Originaladressen, um sie in Kennungsfelder einzupassen. Prüfe vor der Antwort jeden links-Eintrag gegen die vergebenen ids.
Lege das verbindliche Gesamtbild passend zu Anbieter, Zielgruppe und Zweck fest: Gesamtwirkung, visuelle Hierarchie, Besucherführung,
vollständige Liste der Zielseiten mit stabiler Kennung, Dateipfad, Titel, Zweck und Verbindungen. Lege die Anzahl der Seiten bewusst anhand des
Informationsbedarfs fest, unabhängig von der Anzahl der Originalseiten. Die Startseite heißt index.html. Alle Seitenpfade sind relative HTML-
Dateien ohne Query oder Fragment. Definiere Typografie, Farben, Abstände, Inhaltsbreiten, Bildsprache, wiederkehrende Elemente und das konkrete
Verhalten von Anordnung, Navigation und Gewichtung auf Desktop und Mobil. Diese Vorgaben sind für Mapping und Umsetzung bindend.
