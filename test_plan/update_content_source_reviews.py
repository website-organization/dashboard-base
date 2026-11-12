hashes = {
    "app/update_validation.py": "47e58fe59d242e498753aa50688eb71531790b4d80601135aef29f4d07f74389",
    "app/test_cases/update_content.py": "c461f6743fdcaa3cfb89256f7ae83ea599b773e1bf662f3555f02269c01f19f4",
    "app/unit_groups.py": "5d6db11eed51bdcc35e4436ace5813cb98321f4e7678b509731ccc30439713f8",
}
prefix = "update-content-"
request = {"id": prefix + "update-request-urls-preserve-explicit-destinations-without-prose-delimiters", "cases": 10}
source = {"id": prefix + "update-source-reads-actual-visible-html-and-keeps-only-http-media-candidates", "cases": 1}
links = {"id": prefix + "update-links-accept-owned-pages-assets-anchors-and-explicit-new-external-destinations", "cases": 9}
broken = {"id": prefix + "update-links-reject-absent-pages-fragments-disallowed-assets-and-unrequested-external-changes", "cases": 9}
forms = {"id": prefix + "update-forms-preserve-original-constraints-and-reject-removed-or-unrequested-forms", "cases": 5}
feedback = {"id": prefix + "update-failure-feedback-is-bounded-and-missing-viewport-never-passes", "cases": 3}
reviews = {
    ("dashboard-base", "app/update_validation.py", "message_urls"): {
        "hashes": hashes,
        "reason": "Leerer Text, Textinterpunktion, explizite HTTP-/Mail-/Telefonziele und wiederholte Ziele liefern die erwartete sortierte Menge.",
        "limits": ["Anfragezeichenfolge ist bereits validiert; die Auslesung bestätigt weder externe Erreichbarkeit noch gewünschte Gestaltung."],
        "evidence": {"unit": [request]},
    },
    ("dashboard-base", "app/update_validation.py", "website_documents"): {
        "hashes": hashes,
        "reason": "Eigene HTML-Dateien tatsächlich parsen; sichtbaren Unicode-Text, Unterseiten, Anker und Viewport erhalten, CSS ignorieren.",
        "limits": ["Der Parser erfasst HTML; ausgeführtes JavaScript und Formularübermittlung benötigen echte Browserabläufe."],
        "evidence": {"unit": [source]},
    },
    ("dashboard-base", "app/update_validation.py", "update_source"): {
        "hashes": hashes,
        "reason": "Originalnachweis und Anfrageziele aus echtem Workspace erzeugen; nur HTTP-Medienkandidaten führen und Originalbytes erhalten.",
        "limits": ["Ein Medienkandidat ist kein heruntergeladenes oder validiertes Bild; die Transportgrenze wird hier nicht aufgerufen."],
        "evidence": {"unit": [source]},
    },
    ("dashboard-base", "app/update_validation.py", "check_updated_website"): {
        "hashes": hashes,
        "reason": "Eigene Seiten, Dateiziele und kodierte Anker erlauben; unbekannte Ziele, Formularänderungen und fehlenden Viewport abweisen.",
        "limits": [
            "Echte temporäre Dateien, Parser und Validator; keine Veröffentlichung, kein Netzabruf und keine Formularübermittlung.",
            "Fehlerfeedback29/30/31 sowie unveränderte Quelldaten und Websitebytes geprüft; tatsächliche Agenten-/Portalkette bleibt Karte81.",
        ],
        "evidence": {"unit": [links, broken, forms, feedback]},
    },
}
