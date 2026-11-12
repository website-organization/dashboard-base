payment_hashes = {
    "app/payment_matching.py": "0014878f551a809380aabe2161bb1b97858f899620144ceba60bdc0f3903dbf4",
    "app/test_cases/payment_rules.py": "62ef6d9ad2874e1c42f99ac5d93ee1cab75481fd46369b082cc69f09d6b318ec",
}

reviews = {
    ("dashboard-base", "app/payment_matching.py", "payment_status"): {
        "hashes": payment_hashes,
        "reason": "Nichtzuordnung, bewusst ignorierte Buchung, manuelle/automatische Zuordnung und negative Erstattung getrennt ausweisen.",
        "limits": ["Verwendet geprüfte Zahlungswerte; Bankimport, Rechnungsnachweis und tatsächlicher Saldo werden separat transaktional geprüft."],
        "evidence": {"unit": [{"id": "payments-payment-status-combinations", "cases": 5}]},
    },
    ("dashboard-base", "app/payment_matching.py", "assign_payment"): {
        "hashes": payment_hashes,
        "reason": "Nur Zuordnung/Status/Version ändern; Rechnungswechsel entfernt Erstattungslink, Wiederholung bewahrt Version und Bankwerte.",
        "limits": ["Reine Wertobjektänderung; Datenbanksperren, konkurrierende Entscheidungen und Audit-Rollback bleiben Integrationsverhalten."],
        "evidence": {"unit": [{"id": "payments-assignment-idempotency-and-immutable-bank-values", "cases": 1}]},
    },
    ("dashboard-base", "app/payment_balance.py", "refund_links"): {
        "hashes": {
            "app/payment_balance.py": "0c80f0b919838817c3aafdd90c6d4721daabe4e1042dd6aba3ae77ec61948dc0",
            "app/test_cases/payment_rules.py": "62ef6d9ad2874e1c42f99ac5d93ee1cab75481fd46369b082cc69f09d6b318ec",
        },
        "reason": "Gegenbetrag, Gegenkonto und Buchungsfolge; Mehrdeutigkeit, explizite Wahl, Doppelverwendung und Wiederholung prüfen.",
        "limits": ["Erwartet verifizierte EUR-Buchungen derselben Rechnung; Saldo, ursprüngliche Bankbytes und Persistenz sind separat integriert."],
        "evidence": {
            "unit": [
                {"id": "payments-refund-link-requires-amount-counterparty-and-order", "cases": 5},
                {"id": "payments-refund-ambiguity-explicit-choice-and-no-double-use", "cases": 1},
            ]
        },
    },
    ("dashboard-base", "app/customer_identity.py", "valid_customer_code"): {
        "hashes": {
            "app/customer_identity.py": "6695f32da474997159ba09050a6f10f571a39383990329c725bd74bfed2d56d2",
            "app/test_cases/domain_identity.py": "66df7ae384ec7879149b2054b1d6adb0f62c55b2d978b1399da5edd2d4edbab4",
            "app/test_cases/websites.py": "8510d577b183ca5d7404cb39a624868711b3c931d0fa6145adab2cc419afe1f4",
        },
        "reason": "Genau zehn ASCII-Zeichen, Groß-/Kleinbuchstaben/Ziffern/_/-, 9/10/11 Zeichen, falsche Typen, Unicode und Kontrollzeichen.",
        "limits": ["Kennungsformat ist keine Authentisierung; Passwort-/Sitzungsprüfung und Mandantenzugriff sind separate Regeln."],
        "evidence": {"unit": [{"id": "customer-code", "cases": 6}, {"id": "identity-customer-code-character-classes", "cases": 9}]},
    },
}
