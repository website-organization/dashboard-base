checks = {
    "capture": ("Erfasste Originaldaten", (), "Alle Originalseiten und Bedienzustände sind vollständig erfasst."),
    "planning": ("Nachbauplanabgleich", (), "Alle Nachbauentscheidungen erfüllen den Original- und Funktionsvertrag."),
    "implementation": ("Übernommene Umsetzung", (), "Die Generierung wurde übernommen; alle beauftragten Seiten sind vorhanden."),
    "technical_cleanup": ("Technische Freigabe", (), "Der unveränderte Dateistand besitzt die bestandene technische Bereinigung."),
    "media": ("Medien", (), "Alle vorgesehenen Mediendateien sind vorhanden und unverändert eingebunden."),
    "media_quality": (
        "Medienqualität der fertigen Darstellung",
        (),
        "Bilder und Panoramaansichten sind in ihrer Desktop-/Mobil-Darstellung mindestens so gut nutzbar wie im Original.",
    ),
    "static_media_references": ("Medienreferenzen", (), "Alle eingebundenen Medien verweisen auf vorhandene Dateien."),
    "content": ("Original- und Planabgleich", (), "Inhalte, Links, Formulare und Medien entsprechen Original und Plan."),
    "test_plan": (
        "Vollständiger Prüfplan",
        (),
        "Original, Nachbauplan und Website sind vollständig durch ausführbare Prüfungen mit Belegen abgedeckt.",
    ),
    "selective_build": (
        "Website-Build",
        (),
        "Der geprüfte Dateistand ergibt ein vollständiges versioniertes Website-Artefakt.",
    ),
    "built_downloads": ("Inhalte gebauter Downloads", (), "Alle gebauten Downloads erhalten ihre ursprünglichen Informationen."),
    "publication": ("Geschützte Vorschau bereitstellen", ("selective_build",), "Die Vorschau liefert genau den geprüften Website-Stand."),
    "reachability": ("Erreichbarkeit", ("publication",), "Die veröffentlichte Vorschau ist vollständig erreichbar."),
    "preview_protection": ("Vorschau-Schutz", ("publication",), "Unberechtigte Aufrufe bleiben gesperrt; berechtigte Aufrufe funktionieren."),
    "browser": (
        "Darstellung und Funktionen auf Desktop und Mobil",
        ("publication",),
        "Alle geplanten Inhalte und Funktionen bestehen die Browserprüfung auf Desktop und Mobil.",
    ),
}


def checks_for(review):
    report = review.get("acceptance", {})
    if review.get("pipeline", {}).get("technical_cleanup_policy") or "technical_cleanup" in report.get("checks", {}):
        return checks
    return {
        **{name: definition for name, definition in checks.items() if name != "technical_cleanup"},
        "formatting": ("Formatierung", (), "Website-Dateien erfüllen die Format- und Dateiregeln."),
        "lint": ("Lint und Typprüfung", (), "Lint und Typprüfung bestehen ohne Fehler oder Warnungen."),
    }


def acceptance_ready(review):
    report = review.get("acceptance", {})
    plan = report.get("plan", {})
    return (
        not any(not entry.get("resolved_by") for entry in review.get("round_findings", []))
        and report.get("policy") == 1
        and plan.get("complete") is True
        and plan.get("execution_ready", True) is True
        and {entry.get("id") for entry in plan.get("checks", []) if entry.get("required")} == set(checks_for(review))
        and all(report.get("checks", {}).get(name, {}).get("status") == "PASSED" for name in checks_for(review))
    )
