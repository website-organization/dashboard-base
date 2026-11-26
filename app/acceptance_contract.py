checks = {
    "implementation": ("Übernommene Umsetzung", (), "Die Generierung wurde übernommen; alle beauftragten Seiten sind vorhanden."),
    "formatting": ("Formatierung", (), "Website-Dateien erfüllen die Format- und Dateiregeln."),
    "media": ("Medien", (), "Alle vorgesehenen Mediendateien sind vorhanden und unverändert eingebunden."),
    "media_quality": (
        "Medienqualität der fertigen Darstellung",
        ("browser",),
        "Bilder und Panoramaansichten sind in ihrer Desktop-/Mobil-Darstellung mindestens so gut nutzbar wie im Original.",
    ),
    "static_media_references": ("Medienreferenzen", ("media",), "Alle eingebundenen Medien verweisen auf vorhandene Dateien."),
    "content": ("Original- und Planabgleich", ("formatting",), "Inhalte, Links, Formulare und Medien entsprechen Original und Plan."),
    "lint": ("Lint und Typprüfung", ("formatting",), "Lint und Typprüfung bestehen ohne Fehler oder Warnungen."),
    "test_plan": (
        "Vollständiger Prüfplan",
        ("selective_build",),
        "Original, Nachbauplan und Website sind vollständig durch ausführbare Prüfungen mit Belegen abgedeckt.",
    ),
    "selective_build": (
        "Website-Build",
        ("implementation", "formatting", "media", "static_media_references", "lint"),
        "Der geprüfte Dateistand ergibt ein vollständiges versioniertes Website-Artefakt.",
    ),
    "publication": ("Geschützte Vorschau bereitstellen", ("selective_build",), "Die Vorschau liefert genau den geprüften Website-Stand."),
    "reachability": ("Erreichbarkeit", ("publication",), "Die veröffentlichte Vorschau ist vollständig erreichbar."),
    "preview_protection": ("Vorschau-Schutz", ("publication",), "Unberechtigte Aufrufe bleiben gesperrt; berechtigte Aufrufe funktionieren."),
    "browser": (
        "Darstellung und Funktionen auf Desktop und Mobil",
        ("test_plan", "reachability", "preview_protection"),
        "Alle geplanten Inhalte und Funktionen bestehen die Browserprüfung auf Desktop und Mobil.",
    ),
}


def acceptance_ready(review):
    report = review.get("acceptance", {})
    plan = report.get("plan", {})
    return (
        report.get("policy") == 1
        and plan.get("complete") is True
        and plan.get("execution_ready", True) is True
        and {entry.get("id") for entry in plan.get("checks", []) if entry.get("required")} == set(checks)
        and all(report.get("checks", {}).get(name, {}).get("status") == "PASSED" for name in checks)
    )
