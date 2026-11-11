behaviors = [
    {
        "id": "bounded-source-health-child-protocols-and-owned-process-lifecycle",
        "catalog_group": "http",
        "purpose": "Website-Quellen und Healthbefunde vollständig aus isolierten Kindprozessen übernehmen und Fehler ohne Teilerfolg erhalten",
        "sources": [
            "app/source_process.py",
            "app/site_health_process.py",
            "app/site_health_http.py",
            "app/site_health_result.py",
            "app/probe_protocol.py",
        ],
        "expected": "Keine unvollständige Quelle, kein widersprüchlicher grüner Healthstatus und kein überlebender eigener Prozess nach Zeitlimit",
        "input_classes": [
            "Vollständige tatsächliche SourceDocument-Struktur gegenüber defektem JSON, falschen Containern, Seiten-/Feldtypen und leerem Text",
            "Quellantwort2MiB±1, Seiten19/20/21, Eingabe4095/4096/4097, Frist120±0.001 sowie fehlende/falsche/boolsche/nichtendliche Werte",
            "Healthantwort32767/32768/32769, Frist60±0.001, Zugang4095/4096/4097, erlaubte und falsche anonyme HTTP-Statuswerte",
            "Healthstatus als Liste/Objekt/Bool, falsche Fehlerlisten/Probecontainer/HTTP-Typen/Digests/Weiterleitungen und Ergebniswidersprüche",
            "Bisherige tatsächliche HTTP-Framing-/TLS-/Weiterleitungsfälle bleiben bei gemeinsam genutzter Ergebnisbewertung unverändert gültig",
            "Timeout gegenüber Unterbrechung/Transportfehler: eigene Prozessgruppe beenden und Kind abwarten; niemals fremde Gruppe adressieren",
            "Echte Quell-/Healthmodule mit defektem JSON und file-URLs: Exit2, stdout leer, Diagnosekanal wie im Elternprozess verworfen",
            "Tatsächliche eigene JSON-Fixtureprogramme über OS-Pipes sowie Kind und Enkelprozess bei echtem Zeitlimit vollständig beenden",
        ],
        "dependencies": [
            "Unit: Popen-/Prozessgruppen-Systemaufrufe kontrolliert; echte JSON-/Schema-/HTTP-Ergebnislogik bleibt aktiv",
            "Prozessintegration: reale Pythonmodule für ungültige Anfragen; gültige Antworten und Timeout von ausdrücklich eigenen Fixtureprogrammen",
        ],
        "state_changes": "Nur eigene temporäre Dateien und Prozessgruppen; keine Datenbank, echte Konten, HTTP-Ziele oder Veröffentlichung",
        "integration_cases": ["integration.website_probe_processes.ActualWebsiteProbeProcessCases"],
        "additional_required": [
            "Inhalte verschachtelter Formulare/Medien/Skripte separat durch ihre bestehenden Parser-/Erhaltungsprüfungen abdecken",
            "Vollständige Websiteerstellung und periodische produktive HTTP/TLS-Prüfung mit realem Hosting ergänzend in Karte81 abnehmen",
        ],
    },
]
