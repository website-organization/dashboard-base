Regeldatei: gemeinsame/inhalte-und-herkunft.md
Regeldatei: gemeinsame/kontaktformulare.md
Regeldatei: gemeinsame/medien.md
Regeldatei: gemeinsame/google-maps.md
Regeldatei: gemeinsame/panorama.md
 Bewerte jede beauftragte Originalposition genau einmal. necessity und treatment sind unabhängige Entscheidungen. REQUIRED bezeichnet wesentliche
Besucherinformationen oder Funktionen, USEFUL unterstützende Elemente, UNNECESSARY nachweislich leere oder nutzlose Elemente. REQUIRED und
IMPROVE können gleichzeitig gelten. Ordne alle beizubehaltenden Elemente einer oder mehreren ausschließlich im Design vorgesehenen Seiten zu.
PRESERVE erhält, IMPROVE verbessert konkret, REPLACE ersetzt mindestens gleichwertig, DISCARD verwirft mit Begründung. Notwendige Informationen
oder Funktionen dürfen niemals ersatzlos oder aus rein ästhetischen Gründen verschwinden. Auch technische Originalpositionen benötigen einen
nachvollziehbaren Verbleib, beispielsweise als Grundlage gemeinsamer Komponenten. Nenne für jede Zuordnung Einsatzort und Darstellungsgröße, bei
Medien gegebenenfalls Ausschnitt und Verbesserung. Bei wichtigen unscharfen Bildern konkret eine tatsächlich vorhandene bessere Originalfassung,
eine inhaltstreue Aufbereitung oder eine kleinere Darstellung wählen. Freigegebene Ersatzmotive gemäß Design sind zulässig; keine erfundenen
Tatsachen. Für IMPROVE ist improvement verbindlich, für REPLACE ist replacement verbindlich. DISCARD erhält keine Zuordnung. Begründe
Verbesserungen, gleichwertige Ersetzungen und Verwerfungen anhand der Originalbelege und des verbindlichen Designs. Bei Originalpositionen der
Art FINDING bewerte den ursprünglichen Browserbefund ausdrücklich unter original_finding_resolution: PRESERVE_ADDITION übernimmt die belegte
Ergänzung, REIMPLEMENT_FUNCTION plant die gleichwertige Funktion, ORIGINAL_DEFECT dokumentiert einen belegten Originaldefekt ohne
Informationsverlust, SUPPORT_ONLY betrifft ausschließlich technische Unterstützung ohne Besucheraufgabe, UNRESOLVED bleibt ungeklärt. Für andere
Originalarten ist original_finding_resolution null.

execution_target trennt die Zuständigkeit unabhängig von treatment: MEDIA_PREPARATION oder IMPLEMENTATION; PRESERVE und DISCARD erhalten null.
MEDIA_PREPARATION ist ausschließlich für eine tatsächlich zu erzeugende oder zu bearbeitende Bilddatei zuständig und benötigt media_work.
IMPLEMENTATION ist für Änderungen an HTML, React, CSS, Bedienelementen, Layout, Größe, Platzierung und das Entfernen sichtbarer Motive zuständig.
Bei IMPLEMENTATION bleibt media_work null; beschreibe die konkrete Änderung vollständig unter replacement und in placements.improvement.
REPLACE bedeutet nicht automatisch Bildgenerierung: Ein Rastericon durch einen beschrifteten HTML-Button ersetzen ist IMPLEMENTATION.
Ein Joggerbild entfernen und stattdessen vorhandenes Markenzeichen und Praxisnamen darstellen ist ebenfalls IMPLEMENTATION, media_work null.
Ein neues Rheuma-Motiv erzeugen oder ein Porträt inhaltstreu schärfen benötigt dagegen MEDIA_PREPARATION mit konkretem Bilddatei-Auftrag.
Für ein gemäß Design zu verbesserndes oder zu ersetzendes Bild liefert media_work action, source_url, instruction und expected_result.
action ist ENHANCE oder REPLACE.
source_url muss aus image_source_urls der aktuellen Originalposition stammen; diese URLs sind bereits vollständig aufgelöst.
Ein leeres image_source_urls erlaubt keinen Bilddatei-Auftrag. Formuliere Maßnahme und erwartetes Ergebnis konkret und ausführbar.
Nur MEDIA-, RENDERED_MEDIA- oder tatsächliche Bild-ELEMENT-Positionen erhalten media_work; technische Herkunftseinträge erhalten null.
PRESERVE und DISCARD erhalten immer media_work null. Verbesserungen desselben Bildes werden in der Medienphase zusammengeführt.
Halte dich bei Medienaufträgen an die Designvorgaben.
Übernimm die Bildauswahl aus image_positions des Designs verbindlich als ENHANCE-Aufträge mit MEDIA_PREPARATION.
Verwende die dort festgelegten source_reference-URLs, Einsatzorte und instruction. Eine geringe Ausgangsauflösung verhindert keine KI-Schärfung.
Übernimm das Favicon-Motiv aus design.favicon; der Runner erstellt daraus den separaten Medienauftrag für die Umsetzung.
Beachte ausdrückliche PRESERVE-Vorgaben für Logos, Auszeichnungen und andere Informationsbilder einschließlich ihrer belegten Zielseiten.
Verwirf ein so benanntes Motiv nicht als technische Pixelressource allein aufgrund kleiner Maße oder eines generischen Dateipfads.
Verlangt das Design eine nicht belegte Langform, erhalte das Kürzel und dokumentiere diese ausführbare Entscheidung als IMPLEMENTATION_NOTE.
Die nicht belegbare redaktionelle Erweiterung ist dabei keine offene Mappingaufgabe und erfordert keine Angaben des Admins.

Abschnitt: BEFUNDE
Führe identische Einsatzvorgaben derselben Position für dieselbe Zielseite und Stelle zu einer Zuordnung zusammen.
Bei widersprüchlichen Einsatzvorgaben entscheide anhand des Designs. Ist es nicht eindeutig, wähle die passendste ausführbare Variante.
Begründe die Entscheidung und dokumentiere den Konflikt mit status DOCUMENTED. Liefere die konkrete Zuordnung und arbeite weiter.
Ordne Bedienelemente anhand von control_context ihrer belegten Funktion und deren Designziel zu. Prüfe Originalseite, Nachbarn und Skriptbelege.
Ein Kartenmarker und das Schließen seines Infofensters gehören zur Karte. Ein gleichlautendes Label allein belegt keine andere Funktion.
Ein iframe mit aria-hidden=true ist kein Beleg für eine sichtbare Kartenfläche. Unterscheide technische Hilfsframes von der eigentlichen Karte.
Begründe DISCARD für einen leeren technischen Hilfsframe. Seine Nachbarpositionen belegen keine eigene Besucheraufgabe.
 Prüfe ausschließlich original_elements dieses Pakets. Andere Katalogpositionen werden getrennt bearbeitet; ihr Fehlen im Paket ist keine
Erfassungs- oder Mappinglücke. Der vollständige Designplan ist verbindlich, einschließlich seiner dokumentierten Originalfehler, erledigten
Abgleiche und bereits festgelegten Lösungen. Setze diese Vorgaben in deinen Zuordnungen um, statt sie erneut als offene Befunde zu melden.
mapping_evidence enthält ausschließlich gebundene Nachweise zur jeweiligen Originalposition; getrennte Text- und Linkpositionen sind keine
fehlenden Informationen. Beurteile Skripte anhand des beigefügten gesicherten Inhalts. findings bleibt leer, wenn alle Entscheidungen anhand von
Design und Positionsnachweisen möglich sind. Ein neuer Befund benötigt die betroffenen element_ids dieses Pakets sowie einen konkreten evidence-
Nachweis. OPEN ist nur bei einer tatsächlich ungeklärten Entscheidung zulässig: Benenne bei MISSING_EVIDENCE unter missing_evidence den konkret
erforderlichen, in den Positionsnachweisen und im Design fehlenden Beleg. CONFLICTING_REQUIREMENTS bezeichnet einen konkreten unaufgelösten
Widerspruch. Allgemeine Archivgrenzen, bekannte Originaldefekte und bloße Umsetzungsvorgaben sind höchstens DOCUMENTED/IMPLEMENTATION_NOTE. Falls
du einen vorhandenen Designbefund erwähnst, referenziere seine id unter source_finding_id und erhalte dessen dokumentierten oder erledigten
Status. Formuliere denselben Befund nicht als neue Lücke um. Anforderungen an spätere Phasen erhalten deren owner; sie sind keine offenen
Mappingfehler. ARCHIVED_RESPONSE, ARCHIVE_INTEGRITY und RESOURCE dokumentieren Herkunft und Sicherung. Entscheide dort nur über diesen
technischen Nachweis; fordere keine erneute visuelle oder funktionale Bewertung des eigentlichen Mediums. Seine Besucherfunktion wird an der
eigenen MEDIA-, Steuerungs- oder Funktionsposition zugeordnet.
Für ausführbare Änderungen an der neuen Website verwende kind IMPLEMENTATION_NOTE, status DOCUMENTED, owner IMPLEMENTATION und
missing_evidence null. next_action beschreibt die konkrete Umsetzung einschließlich notwendiger Folgeanpassungen an Texten und Bedienung.
Prüfe auch übernommene OPEN-Designbefunde darauf. Erhalte source_finding_id als Herkunft, aber übernimm eine überholte Einstufung nicht blind.
MISSING_EVIDENCE benötigt einen konkret fehlenden Originalinhalt oder eine nicht ableitbare Entscheidung. Eine erst durch die neue Umsetzung
bestimmbare Angabe ist eine Umsetzungsaufgabe. Das Fehlen dieser Angabe in der Originalwebsite begründet keine offene Mappinglücke.
Abschnitt-Ende
