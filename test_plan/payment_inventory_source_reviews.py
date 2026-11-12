inventory_hashes = {
    "app/payment_inventory.py": "931b8e1587475df7b0cbfdaa8cad63389ab3c61d96afa76bcaad99eaacc5b888",
    "integration/payment_inventory.py": "b3031402132e3132cd542fde5e4b6c2b3daed60c77e3f44b272e92b1ef9e6f83",
}

query_evidence = {
    "integration": [
        {
            "id": "integration.payment_inventory.ActualPaymentInventoryCases."
            "test_actual_sql_requires_unique_known_standalone_reference_and_consistent_assignment",
            "cases": 10,
        }
    ]
}

reviews = {
    ("dashboard-base", "app/payment_inventory.py", "payment_inventory_query"): {
        "hashes": inventory_hashes,
        "reason": "Tatsächliche PostgreSQL-Ergebnisse für zehn Referenz-/Zuordnungsklassen; doppelte gleiche Referenz bleibt eindeutig.",
        "limits": ["SQL-Filter ist keine Zahlungsfreigabe; Betrag/Währung/Banknachweis und schreibende Zuordnung werden separat geprüft."],
        "evidence": query_evidence,
    },
    ("dashboard-base", "app/payment_inventory.py", "referenced_invoice"): {
        "hashes": inventory_hashes,
        "reason": "Dieselben zehn tatsächlichen Buchungen müssen in Python und PostgreSQL dieselbe bekannte Rechnung oder keine liefern.",
        "limits": ["Validiert die Anzeigezuordnung, nicht Zahlungseingang oder Kundenberechtigung; Rollen schützt die tatsächliche API."],
        "evidence": query_evidence,
    },
    ("dashboard-base", "app/routes/payments.py", "list_payments"): {
        "hashes": {
            **inventory_hashes,
            "app/routes/payments.py": "76dc382eb437190fd53d7e1741a59760df9cd95dafb3f092b986524652b896ff",
        },
        "reason": "Echte SQL-Seiten/Status-/Prüfbedarf-Filter, Überzahlung und Erstattungslink sowie400/401/403 ohne Zustandsänderung.",
        "limits": ["Nur lesender Zahlungsbestand; Schreibentscheidungen, Audit und Providerkommunikation sind getrennte Prüfgruppen."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.payment_inventory.ActualPaymentInventoryCases."
                    "test_actual_api_filters_pages_and_role_guards_preserve_payment_state",
                    "cases": 12,
                }
            ]
        },
    },
}
