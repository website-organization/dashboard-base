behaviors = [
    {
        "id": "actual-freelancer-statistics-period-and-owner-scope",
        "catalog_group": "jobs",
        "purpose": "Zugewiesene Kontakte und bezahlte Kunden pro Freelancer nach Berliner Zuweisungstagen korrekt zählen",
        "sources": ["app/freelancer_statistics.py"],
        "expected": "Nur eigene Statistik für Freelancer; Adminauswahl, Tagesgrenzen und50EUR je bezahltem Kunden ohne doppelte SQL-Zeilen",
        "input_classes": [
            "Zuweisung genau am Berliner Tagesbeginn und vor/exakt Ende; Sommerzeitwechsel mit23 und25 Stunden",
            "NOT_CALLED/REJECTED/NOT_REACHED/EMAIL_APPROVED; PAID/PARTIAL und Kontakt ohne Rechnung",
            "Zwei Freelancer, gesamte Adminübersicht, gezielte Adminauswahl und leerer Zeitraum",
            "Anonyme Sitzung, fremde Freelancer-ID, Nicht-Freelancer-ID, unbekannte oder außerhalb des Wertebereichs liegende ID",
            "Fehlendes Anfangs-/Enddatum, nicht existierender/nicht kanonischer/umgekehrter Zeitraum und maximaler Kalendertag",
        ],
        "dependencies": ["Tatsächliche PostgreSQL-Zuweisungen/Kunden/Rechnungen, authentifizierte API und unveränderte ZoneInfo-Regeln"],
        "state_changes": "Leseabfragen ändern weder Zuweisungen noch Rechnungsstatus und erzeugen keine Jobs",
        "integration_cases": ["integration.freelancer_statistics.ActualFreelancerStatisticsCases"],
        "additional_required": [
            "Rechnungszahlung und Saldo durch separate Zahlungsintegration prüfen; die Übersicht löst keine Auszahlung aus",
            "Frontend-Kalenderberechnung und reale Statistikansicht bleiben getrennte Unit-/Browsernachweise",
        ],
    }
]
