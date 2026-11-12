hashes = {
    "app/e2e_versions.py": "ac054cdd20f25189cfc78234a152069ffd1403b423b2f67a4a8b2beb1cb4a126",
    "app/test_cases/e2e_versions.py": "c46b852942a0ff27e842e6a388da34eb0bc7cc464c4f58f76ee6a10a61a4df21",
    "app/unit_groups.py": "5d6db11eed51bdcc35e4436ace5813cb98321f4e7678b509731ccc30439713f8",
}
prefix = "reports-"
format_check = {"id": prefix + "software-release-requires-full-lowercase-commit-or-explicit-local-without-trailing-data", "cases": 17}
snapshot = {"id": prefix + "backend-version-snapshot-preserves-previous-release-and-never-mutates-or-invents-unknown-versions", "cases": 11}
shape = {"id": prefix + "browser-software-versions-validate-exact-fields-components-values-and-unique-pairs", "cases": 24}
count = {"id": prefix + "browser-version-count-has-exact-thirty-two-limit-with-neighboring-counts", "cases": 4}
stored = {"id": prefix + "recorded-version-read-is-stored-evidence-only-with-stable-order-without-current-config-retrofit", "cases": 1}
reviews = {
    ("dashboard-base", "app/e2e_versions.py", "valid_release"): {
        "hashes": hashes,
        "reason": "Voller kleiner Hex-Commit oder explizit local; Typen,39/40/41Zeichen, falsches Alphabet und angehängte Daten prüfen.",
        "limits": ["Formatprüfung attestiert keinen tatsächlichen Code; gebaute Images und geladene Seiten brauchen eigene Nachweise."],
        "evidence": {"unit": [format_check]},
    },
    ("dashboard-base", "app/e2e_versions.py", "backend_versions"): {
        "hashes": hashes,
        "reason": "Vorherige Stände ohne Mutation erhalten, neue gültige Konfiguration einmal ergänzen und beschädigte Vorgeschichte abweisen.",
        "limits": ["Konfiguration ist kontrollierte Unit-Grenze; tatsächliche Worker-Ausführung, erster Start und Wiederaufnahme sind Integration."],
        "evidence": {"unit": [snapshot]},
    },
    ("dashboard-base", "app/e2e_versions.py", "validate_browser_versions"): {
        "hashes": hashes,
        "reason": "Exakte Felder, bekannte Komponenten und eindeutige Paare; ungültige Typen sowie32Nachweise±1 abweisen.",
        "limits": ["Validierte kontrollierte Meldung ist kein tatsächlicher Browserlauf; native Code-/Seitenaufnahme separat prüfen."],
        "evidence": {"unit": [shape, count]},
    },
    ("dashboard-base", "app/e2e_versions.py", "recorded_versions"): {
        "hashes": hashes,
        "reason": "Nur gespeicherte gültige Angaben geordnet deduplizieren; fehlende alte Nachweise niemals aus aktueller Konfiguration erfinden.",
        "limits": ["SQL-Zuordnung und Website-Pakete sind eigene Integrationsgrenzen; Berichtmodal und Download sind Browserabnahme."],
        "evidence": {"unit": [stored]},
    },
}
