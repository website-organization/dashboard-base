hashes = {
    "app/form_feedback.py": "9db3697fe866536c52311c07fbecb6473fe383c27e186ab96f3ed61906dc4770",
    "app/test_cases/form_feedback.py": "1c1a9b9c595c17f0cb76c6477c3695c45afd030bec246096b5ed485794ef2915",
}
prefix = "source-repair-"
evidence = [
    {"id": prefix + "form-repair-comparison-preserves-defaults-order-and-duplicate-fields-without-mutation", "cases": 1},
    {"id": prefix + "form-repair-reports-exact-changed-properties-without-echoing-field-names-values-patterns-or-urls", "cases": 13},
    {"id": prefix + "form-repair-bounds-field-details-and-identifies-missing-unexpected-and-closest-candidate-forms", "cases": 6},
    {"id": prefix + "actual-source-parser-returns-precise-multi-page-form-feedback-and-still-rejects-until-original-contracts-match", "cases": 1},
]
reasons = {
    "form_contract": "Parservertrag mit identischen Standardwerten; Felder und Eingaben unverändert erhalten.",
    "unmatched_fields": "Kanonischer Vergleich erhält Mehrfachfelder und akzeptiert echte Reihenfolgeänderung; fehlende/zusätzliche Indizes genau.",
    "changed_field_attributes": "Nur fest erlaubte Attributnamen; geänderte Namen/Vorgaben nicht ausgeben; fehlende Eigenschaften unterscheiden.",
    "compare_form_contracts": "Alle Formular-/Feldänderungsklassen geprüft;7/8/9 Änderungen, höchstens8 Details und genaue Restzahl ohne Mutation.",
    "form_repair_feedback": "Fehlendes Formular, nächstpassender Kandidat und bevorzugter Index; tatsächlicher Parserfehler bleibt streng abgelehnt.",
}
required_checks = {
    "form_contract": [0, 1, 2, 3],
    "unmatched_fields": [0, 1, 2, 3],
    "changed_field_attributes": [1, 2, 3],
    "compare_form_contracts": [0, 1, 2, 3],
    "form_repair_feedback": [2, 3],
}

reviews = {
    ("dashboard-base", "app/form_feedback.py", function): {
        "hashes": hashes,
        "reason": reason,
        "limits": [
            "Interne Eingaben stammen aus SourceDocument; kein Validator beliebiger API-Objekte und keine behauptete Formularübermittlung.",
            "Die Ähnlichkeitswahl liefert Reparaturhinweise; ausschließlich die unveränderte Signaturprüfung entscheidet über Übernahme.",
        ],
        "evidence": {"unit": [evidence[index] for index in required_checks[function]]},
    }
    for function, reason in reasons.items()
}
