behaviors = [
    {
        "id": "actual-update-rebase-and-version-bound-recovery",
        "purpose": "Bei konkurrierender Quelländerung nur den eigenen Änderungsbuild zurücksetzen und passenden Prüfstand wiederherstellen",
        "sources": ["app/update_rebase.py"],
        "expected": "Höchstens zwei Wiederaufnahmen; fremde Assets und verlorene Worker unverändert; nur exakt passender Commit wählt Historie",
        "input_classes": [
            "echter Gitvorfahr und neuere Quelle; erster/zweiter erlaubter gegenüber drittem abgewiesenen Neustart",
            "fehlender Commit, unbekanntes Gitobjekt und tatsächlich divergenter Geschwistercommit",
            "gültige gegenüber verlorener Lease; eigene/fremde gespeicherte Assets und unveränderte Auftragsidentität",
            "aktueller, archivierter und unbekannter veröffentlichter Commit; initialer Build ohne Änderungsauftrag",
        ],
        "dependencies": ["echtes isoliertes PostgreSQL, Git und gespeicherte Portalautorisierung; keine Agent-/Netzwerkanfragen"],
        "state_changes": "Eigene Assets entfernen und Prüfstand zurücksetzen; archivierte Auswahl nur im Speicher, fremde SQL-Zeilen erhalten",
        "integration_cases": ["integration.update_recovery.ActualUpdateRecoveryCases"],
        "additional_required": [],
        "limits": ["Tatsächliche Agenten-/Veröffentlichungskette separat im Geschäfts-E2E; hier nur die Wiederaufnahmegrenze"],
    },
    {
        "id": "actual-domain-capacity-loss-and-fenced-failure-recovery",
        "purpose": "Veröffentlichung bei verlorener Kapazität verschieben und technische Fehler ohne Überschreiben aktiver Freigaben speichern",
        "sources": ["app/domain_publishing.py", "app/domain_completion.py"],
        "expected": "Fehlende Messung stoppt vor externem Git; Versuchsgrenze, manuelle Aktion, Generation und Worker-Lease bleiben maßgeblich",
        "input_classes": [
            "vollständig vorbereiteter eigener Auftrag mit anschließend entfernter Servermessung",
            "Versuch4/5 und JobActionRequired; ersetzte Generation und verlorene Lease",
            "bestehende aktive Veröffentlichung, Freigabe und Reservierung müssen exakt erhalten bleiben",
        ],
        "dependencies": ["echtes isoliertes PostgreSQL und eigene Paketdateien; ganzer publish_domain-Aufruf ohne Attrappen"],
        "state_changes": "WAITING_CAPACITY, WAITING_DEPLOYMENT oder FAILED; keine doppelte Reservierung oder externe Gitverbindung",
        "integration_cases": ["integration.domain_recovery.ActualDomainRecoveryCases"],
        "additional_required": [],
        "limits": [
            "Kapazitätsfehler ist keine erfolgreiche Liveveröffentlichung; tatsächliche DNS-/TLS-/Transportkette separat im Geschäfts-E2E",
            "Andere Abschluss-/Reservierungsgrenzen besitzen eigene vorhandene SQL- und Prozesseingabeklassen",
        ],
    },
]
