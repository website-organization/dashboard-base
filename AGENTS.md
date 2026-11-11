Alle Dateien haben höchstens 150 Zeilen und jede Zeile höchstens 150 Zeichen.
Zeilen bis zur Grenze sinnvoll nutzen; nur für Syntax oder das Zeichenlimit umbrechen.
Keine Kommentare, Docstrings oder READMEs schreiben. Aussagekräftige ausgeschriebene Namen und minimale lesbare Struktur verwenden.
Fachliche Spezifikationen stehen in den zugehörigen Trello-Karten des Boards website-projekt und sind verbindlich.
Dieses Repository enthält Flask, Admin- und Freelancer-Frontend und die Kundenseite.
Lokal genau einen Flask-Dockercontainer und zwei Vite-Server direkt auf dem Host betreiben.
Alle lokalen Start-, Build-, Container- und Prüfschritte ausschließlich über passende Rezepte des Root-Justfiles ausführen.
Keine produktive Compose-Variante erstellen. Produktion erfolgt über GitHub Actions und ArgoCD im separaten dashboard-devops.
Frontend-Code ausschließlich in TypeScript oder TSX schreiben, niemals JavaScript oder JSX.
Vor Commit und Abnahme alle neuen und geänderten Python-, TypeScript-, TSX- und HTML-Dateien über just lint-changed prüfen.
Python mit Ruff einschließlich ungenutzter Imports und Variablen sowie Ruff-Formatprüfung prüfen.
TypeScript mit type-aware ESLint, ungenutzten Imports, Standard-Fehlerregeln, Importprüfung und vollständigem Typecheck prüfen.
HTML mit html-validate und Prettier prüfen. TSX zusätzlich mit JSX-Barrierefreiheitsregeln prüfen.
Linting und Formatprüfung müssen ohne Fehler und Warnungen bestehen. Keine Regelunterdrückung oder stillen Autofixes verwenden.
Jede neue oder geänderte Funktion vor Abnahme tatsächlich manuell mit passenden Justfile-Rezepten prüfen.
Bei UI-Funktionen erforderlichenfalls zusätzlich im Browser klicken. Fehler beheben und erneut prüfen.
Nur erfolgreich manuell geprüfte Funktionen als fertig markieren. Keine Unit- oder End-to-End-Test-Suite erstellen.
Ausnahme laut Karte Kundenseite: begrenzten Admin-Gesamttest der zwei Mock-Kunden mit Zahlungs- und Versand-Mocks erstellen.
Ausnahmen laut Karten 70, 80 und 81: risikobasierte Unit-, Integrations- und End-to-End-Prüfungen mit Steuerung und Berichten im Admin.
Testumfang aus Funktionen, Geschäftsregeln und Risiken ableiten; keine feste Testanzahl als Obergrenze vorgeben.
API-Vertrag als versioniertes OpenAPI-YAML pflegen und Clients ausschließlich über just generate-openapi neu generieren.
Generated Code niemals manuell bearbeiten. API-Typen und Endpunkt-Clients nicht manuell duplizieren.
