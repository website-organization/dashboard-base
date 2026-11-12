prefix = "reports-lead-"
hashes = {
    "app/admin_lead_steps.py": "72443c53156e64e921565ebd8c13b304378c4d926a9498af077b7c7b202d5719",
    "app/test_cases/lead_step_evidence.py": "c25f7f52420e80b40d03da8b58b15b83edc51aeeeafb5f1ba4c0928438e84189",
    "app/test_cases/lead_step_fixtures.py": "6c3d20b6bf6bf62641f845746732c38ed02ee5c92dae949ff10da37dfac493ba",
    "app/unit_groups.py": "146f69e8f27656a65ca55a786ed3194c5a64935a3a395f3e0e81e91afd8cce93",
}
measured = {"id": prefix + "measured-proof-retains-exact-steps-durations-and-decoded-desktop-mobile-images", "cases": 1}
failed = {"id": prefix + "failed-step-keeps-prior-success-and-skips-unexecuted-steps-without-fabricated-times", "cases": 1}
legacy = {"id": prefix + "legacy-and-absent-browser-evidence-never-invent-durations-or-passed-steps", "cases": 3}

reviews = {
    ("dashboard-base", "app/admin_lead_steps.py", "validate_lead_steps"): {
        "hashes": hashes,
        "reason": "Geordnete eigene Schritte; Ganzzahldauer und 300000ms Einzel-/Gesamtgrenze, Fehlerende und exakte Erfolgszuordnung.",
        "limits": ["Nachweise sind kontrollierte Eingaben; tatsächliche Browserbedienung und monotone Messung bleiben eigene E2E-Nachweise."],
        "evidence": {
            "unit": [
                measured,
                failed,
                legacy,
                {"id": prefix + "step-duration-types-and-individual-and-aggregate-exact-limits", "cases": 13},
                {"id": prefix + "step-shapes-order-duplicates-and-unknown-status-fail-closed", "cases": 17},
                {"id": prefix + "measurements-cannot-claim-missing-success-or-continue-after-failure", "cases": 5},
            ]
        },
    },
    ("dashboard-base", "app/admin_lead_steps.py", "lead_result_checks"): {
        "hashes": hashes,
        "reason": "Bestandene/fehlgeschlagene Messung erhalten; nicht ausgeführte Schritte überspringen und alte Berichte ohne erfundene Zeiten.",
        "limits": ["Berichtabbildung verlangt zuvor validierten Browsernachweis; SQL-/Dateibereinigung und echte UI sind gesonderte Prüfgrenzen."],
        "evidence": {"unit": [measured, failed, legacy]},
    },
}
