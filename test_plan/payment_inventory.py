behaviors = [
    {
        "id": "actual-payment-inventory-reference-query-and-api",
        "catalog_group": "payments",
        "purpose": "Zahlungsübersicht nur für eindeutige bekannte Rechnungsreferenzen und konsistente vorhandene Zuordnungen anzeigen",
        "sources": ["app/payment_inventory.py", "app/payment_records.py", "app/routes/payments.py"],
        "expected": "SQL und Python-Referenzauflösung stimmen überein; Seiten und Filter enthalten ausschließlich erlaubte Buchungen",
        "input_classes": [
            "Bekannte Referenz, Kleinschreibung und Wiederholung derselben Referenz; unzugeordnete Buchung und Erstattung",
            "Unbekannte oder zwei verschiedene Referenzen; in fremdes Wort eingebettete Referenz und widersprüchliche Rechnungszuordnung",
            "MATCHED/UNMATCHED/REFUND/IGNORED, unaufgelöste und verknüpfte Erstattung sowie tatsächliche Überzahlung",
            "Drei disjunkte Seiten mit gleicher Gesamtzahl, leere Folgeseite und Seitengröße100",
            "Unbekannter Filter, falscher Zahlentyp und ungültige Seitengrenzen; echte anonyme/Freelancer-/Adminsitzung",
        ],
        "dependencies": ["Echte PostgreSQL-Regex-/Array-/Join-/Filterabfragen und API mit eigenen Rechnungen/Bankbuchungen"],
        "state_changes": "Nur eigene Fixtures; Leseanfragen ändern weder Zahlungsstatus/-version/-referenz noch Zuordnung und erzeugen keine Jobs",
        "integration_cases": ["integration.payment_inventory.ActualPaymentInventoryCases"],
        "additional_required": [
            "Bankabruf, Saldenabgleich und schreibende manuelle Zuordnung gehören zu separaten Integrationsgruppen",
            "Gesendete Rechnungs-E-Mails und die tatsächliche Adminbedienung bleiben getrennte Versand-/Browsernachweise",
        ],
    }
]
