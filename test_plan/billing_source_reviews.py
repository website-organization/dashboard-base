billing_hashes = {
    "app/offer_pricing.py": "8acb3b8cb5fd639fc83ff4c5ab36bc9f13b3de0b344dd9bc022a700b59b84b41",
    "app/test_cases/billing.py": "063235be1ea7f75d3d03b9980c70860c9cc092b35e56a6bd721311f73cdb5cbf",
    "app/test_cases/money_properties.py": "870c37d79188c0c9603efb61aba2ee15004004e9e952cf4192f12747dbed4b63",
}
validation_hashes = {
    "app/billing_settings_validation.py": "85d4ead72a486c8a4e6d0cbe8e7bb2fa6299da4adf049b7747feec41e560eb4b",
    "app/test_cases/billing_validation.py": "e16a91c73377c1dbbfa83910e6d12d971cb67e360a94cd2c3a52813d761fdc92",
    "app/test_cases/billing.py": "063235be1ea7f75d3d03b9980c70860c9cc092b35e56a6bd721311f73cdb5cbf",
}

reviews = {
    ("dashboard-base", "app/offer_pricing.py", "offer_pricing"): {
        "hashes": billing_hashes,
        "reason": "Netto, Brutto, Befreiung und kaufmännische Cent-Grenze; deterministische Preis-/Steuerinvarianten und vertauschte Positionen.",
        "limits": ["Erwartet validierte Preise/Steuern; bestätigte Aufträge, Speicherung und Rechnungsbytes separat als Integration prüfen."],
        "evidence": {
            "unit": [
                {"id": "tax-exclusive", "cases": 1},
                {"id": "tax-inclusive", "cases": 1},
                {"id": "tax-exemption", "cases": 1},
                {"id": "tax-exemption-required", "cases": 1},
                {"id": "billing-pricing-invariants", "cases": 150},
                {"id": "billing-rounding-at-half-cent", "cases": 3},
                {"id": "billing-missing-tax-configuration", "cases": 4},
            ]
        },
    },
    ("dashboard-base", "app/billing_settings_validation.py", "validate_profile"): {
        "hashes": validation_hashes,
        "reason": "Exakte Felder, Typen und Zeichen-/Längenklassen, echte Mailparser, Steuergrenzen, Normalisierung und unveränderte Eingabe.",
        "limits": [
            "Gemeinsame Typ-/Zeichenklassen repräsentativ prüfen; jedes Feld behält eigene Typ-/Steuerzeichen-/UTF8- und Längenwachen.",
            "Prüft Feldformat und Rechnungsreife; tatsächliche Bank-/Steueridentität und DB-Versionierung sind separate Regeln.",
        ],
        "uncovered_reason": "Der leere Ländercode erreicht den Format-Zweig nicht: die davor geprüften acht Betreiberpflichtfelder weisen ihn ab.",
        "evidence": {
            "unit": [
                {"id": "billing-all-field-length-boundaries", "cases": 30},
                {"id": "billing-characters", "cases": 2},
                {"id": "billing-country-and-email-format", "cases": 9},
                {"id": "billing-email-exact-length-boundary", "cases": 3},
                {"id": "billing-field-types-encoding-and-controls", "cases": 46},
                {"id": "billing-missing-extra-and-wrong-container", "cases": 5},
                {"id": "billing-required-operator-and-normalization", "cases": 8},
                {"id": "billing-tax-boundary-and-missing-fields", "cases": 5},
                {"id": "billing-version-and-boolean-types", "cases": 10},
                {"id": "tax-rate-limits", "cases": 6},
            ]
        },
    },
    ("dashboard-base", "app/billing_settings_validation.py", "missing_fields"): {
        "hashes": validation_hashes,
        "reason": "Jedes der elf Rechnungsfelder einzeln und leeres Profil; BIC optional, Nullsteuersatz verlangt Befreiung, keine Eingabeänderung.",
        "limits": ["Erwartet ein bereits normalisiertes Profil aus validate_profile; ersetzt keine erneute Validierung untrusted JSON-Eingaben."],
        "evidence": {
            "unit": [
                {"id": "billing-each-missing-required-field-is-reported-without-mutation", "cases": 11},
                {"id": "billing-tax-boundary-and-missing-fields", "cases": 5},
            ]
        },
    },
}
