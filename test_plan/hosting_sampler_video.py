behaviors = [
    {
        "id": "independent-hosting-measurement-ingestion-during-long-builds",
        "purpose": "Aktuelle Hostingmessungen trotz blockierter Agent-/Buildarbeit dauerhaft übernehmen",
        "sources": ["app/hosting_sampler.py", "app/worker.py", "app/hosting_refresh.py", "app/hosting_history.py"],
        "expected": "Eigener Messwertthread erhält tatsächliche Zeitreihe; keine gelockerten Aktualitäts- oder Kapazitätsgrenzen",
        "input_classes": [
            "fehlende oder vorhandene Hostingkonfiguration; eigener Anwendungskontext und beendeter Thread",
            "Collectorfehler mit privater Diagnose, begrenzte Wiederholung und unveränderte andere Workeraufgaben",
            "tatsächlich geclaimter blockierter Buildauftrag während neuer Dateimessung und PostgreSQL-Übernahme",
            "gleichzeitiger unabhängiger und bisheriger manueller Abruf derselben Messdatei ohne doppelte Zeitreihe",
        ],
        "dependencies": ["isoliertes echtes PostgreSQL", "eigene geschützte Messdateien", "tatsächliche Threads und Worker-Lease"],
        "state_changes": "Nur vorhandene Messübernahme parallel betreiben; Reservierungsbestätigung und eindeutige Messzeitpunkte erhalten",
        "unit_cases": ["app.test_cases.hosting_sampler.HostingSamplerCases", "app.test_cases.worker_bootstrap.WorkerBootstrapCases"],
        "integration_cases": ["integration.hosting_sampler.ActualIndependentHostingSamplerCases"],
        "browser_evidence": ["goal-runtime-real-hosting-starvation-diagnosis.json", "goal-runtime-real-domain-error-image.jpg"],
        "additional_required": [
            "Öffentlich nach Rollout: tatsächlicher langer Agentbuild darf keine Messlücke erzeugen; Domain-/Liveablauf erneut erfolgreich prüfen"
        ],
    },
    {
        "id": "actual-uploaded-video-integrity-and-playback-evidence",
        "purpose": "Videoanhänge durch Formular, Agent, Git, Build und veröffentlichte eigene Website nachvollziehbar prüfen",
        "sources": [
            "browser/video-content.ts",
            "browser/protocol.ts",
            "browser/portal.ts",
            "browser/preview.ts",
            "browser/live.ts",
            "app/mock_browser_proof.py",
            "app/mock_video_evidence.py",
            "app/mock_browser.py",
            "app/mock_run_state.py",
        ],
        "expected": "Kein grüner Änderungsnachweis ohne unveränderten eigenen Upload und tatsächlich abspielbares lokales Video",
        "input_classes": [
            "Desktop1440 und Mobil320, direktes src oder source-Kind sowie semantisch gültige controls-Attribute",
            "veränderte Datei, falscher MIME-Typ, fremde Herkunft, nicht decodierbares oder nicht weiterspielendes Video",
            "echtes Multipartformular mit PNG und MP4; nach Upload veränderte Bytes ergeben keinen grünen Uploadnachweis",
            "vollständige beziehungsweise fehlende Videoprüfpunkte für Update/Vorschau/Live; Teilfehler bleiben fehlgeschlagen",
            "alte neunteilige und neue zehnteilige Browseraufträge; neue Videopflicht ist ausdrücklich wahr oder die Fassung ungültig",
            "gespeicherter alter Bildvertrag bleibt bei Wiederholung erhalten; neue Läufe lassen sich nicht auf Bild-only-Erfolg herabstufen",
        ],
        "dependencies": ["versioniertes eigenes MP4", "tatsächlicher kompilierter Browsercode", "kontrolliertes Loopback-HTTP", "echte JPEG-Prüfung"],
        "state_changes": "Nur eigene Mockaufträge verwenden; erfolgreiche oder fehlgeschlagene Video-Nachweise an den jeweiligen Schritt binden",
        "unit_cases": ["app.test_cases.browser_video_proof.BrowserVideoProofCases", "app.test_cases.frontend.FrontendCases"],
        "integration_cases": ["integration.browser_video_contract.ActualBrowserVideoContractCases"],
        "browser_evidence": ["goal-uploaded-video-controlled-native-proof.json", "goal-uploaded-video-controlled-upload-proof.json"],
        "additional_required": [
            "Kontrollierte HTTP-/Formularprüfungen sind kein Agent-/Git-/Hosting-E2E-Nachweis; vollständige echte Kette bleibt offen"
        ],
    },
]
