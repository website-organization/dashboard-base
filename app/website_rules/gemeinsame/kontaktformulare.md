Diese Regel gilt für Kontakt-, Rückruf- und Terminanfragen, die eine Nachricht an den Betreiber der generierten Website senden.
Mapping ordnet die Formularfunktion ihrer Zielseite zu und beschreibt Zweck, Beschriftungen, Feldtypen, Auswahlwerte,
Pflichtangaben, Absenden und Rückmeldung. Für den Versand ist der zentrale Dashboard-Endpunkt vorgesehen.
Die Umsetzung baut das individuelle Formular anhand dieser Zuordnung. Suche, Anmeldung, Bezahlung und externe Buchung behalten ihre eigene Funktion.
form_materials.customer_form liefert die vollständige action-URL und recipient für Kontaktanfragen dieser Website.
Für ausdrücklich vereinbarte Vorschautests mit eigenem preview_form_contract verwende nur dort den zugehörigen Testvertrag.
Sende per fetch als POST mit Content-Type application/json und credentials omit an action. Übernimm URL und recipient unverändert.
Der JSON-Body enthält recipient und fields als geordnete Liste von Objekten mit label und value. Beide sind Text.
Übertrage die ausgefüllten Angaben mit ihren sichtbaren Beschriftungen, Mehrfachauswahlen mit allen gewählten Werten und Datumsangaben lesbar.
reply_to ist optional. Setze es nur bei angegebener gültiger Besucher-E-Mail. Ein Rückrufformular funktioniert auch allein mit Telefonnummer.
Beispiele für fields sind Name, Telefon, gewünschte Behandlung, Wunschtermin und Nachricht. Der tatsächlich zugeordnete Formularinhalt ist maßgeblich.
Zeige die Bestätigung erst nach HTTP 204. Bei Fehlern die Eingaben erhalten und eine verständliche Rückmeldung anzeigen.
Der Server übernimmt den Versand. Zugangsdaten gehören ausschließlich auf den Dashboardserver. Empfänger und Formular-URL niemals erfinden.
Falls der Runner keinen verwendbaren Empfänger liefert, die fehlende Anbindung dokumentieren und keine erfolgreiche Übermittlung anzeigen.
