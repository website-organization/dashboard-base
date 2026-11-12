queue_hashes = {
    "app/update_queue.py": "bf680f7502b43fe5b199dd015897e455115b02056f5a082817af9b7aae51e184",
    "app/website_updates.py": "ae887228344d353a2e18c4fcc926993645b9aa23080f46c533b53da5f3f892b6",
    "integration/update_queue.py": "288dddd09f102cfbc8d67927543c5dde02888f6d8f7bddaaf0da049411bd2072",
    "integration/update_queue_fixtures.py": "9210129fca77c1a9eda106756226af86172865d54e0075719113377cb09e3a0c",
}

reviews = {
    ("dashboard-base", "app/update_queue.py", "update_request"): {
        "hashes": queue_hashes,
        "reason": "Exakte Payloadklassen und tatsächliche Existenz prüfen, bevor ein eigener Build angelegt wird.",
        "limits": ["Eigene isolierte SQL-Zustände; echte Agenten-/Veröffentlichungskette bleibt als Geschäfts-E2E getrennt."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_exact_payload_and_unchanged_authorization_precede_build_creation_and_resume",
                    "cases": 13,
                },
            ]
        },
    },
    ("dashboard-base", "app/update_queue.py", "prepare_update"): {
        "hashes": queue_hashes,
        "reason": "Tatsächliche Reihenfolge, getrennte Kunden, unveränderte Autorisierung, Idempotenz und genaue Zweistundengrenze.",
        "limits": ["Eigene isolierte SQL-Zustände; echte Agenten-/Veröffentlichungskette bleibt als Geschäfts-E2E getrennt."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_exact_payload_and_unchanged_authorization_precede_build_creation_and_resume",
                    "cases": 13,
                },
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_per_customer_sequence_completed_build_and_two_hour_boundary_use_real_rows",
                    "cases": 7,
                },
            ]
        },
    },
    ("dashboard-base", "app/update_queue.py", "update_lock"): {
        "hashes": queue_hashes,
        "reason": "Zwei echte PostgreSQL-Verbindungen: gleiche Kunden gesperrt, andere frei und Sperre nach Ausnahme freigegeben.",
        "limits": ["Eigene isolierte SQL-Zustände; echte Agenten-/Veröffentlichungskette bleibt als Geschäfts-E2E getrennt."],
        "uncovered_reason": "Verbindungsfehler beim Entsperren invalidiert den Poolzugang und wirft erneut; kein Fachzustand wird geschrieben.",
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_actual_advisory_lock_blocks_same_customer_allows_other_and_releases_after_exception",
                    "cases": 3,
                },
            ]
        },
    },
    ("dashboard-base", "app/update_queue.py", "update_event"): {
        "hashes": queue_hashes,
        "reason": "Ohne Worker kein Protokoll; mit gültiger Lease exakte gespeicherte UPDATE-Ereignisse.",
        "limits": ["Eigene isolierte SQL-Zustände; echte Agenten-/Veröffentlichungskette bleibt als Geschäfts-E2E getrennt."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_exact_payload_and_unchanged_authorization_precede_build_creation_and_resume",
                    "cases": 13,
                },
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_failure_classification_and_lost_worker_lease_preserve_unauthorized_state",
                    "cases": 4,
                },
            ]
        },
    },
    ("dashboard-base", "app/website_updates.py", "update_problem"): {
        "hashes": queue_hashes,
        "reason": "Versuchsgrenze und Aktionserfordernis unterscheiden; verlorene Lease bewahrt gespeicherten Auftragszustand und Protokoll.",
        "limits": ["Eigene isolierte SQL-Zustände; echte Agenten-/Veröffentlichungskette bleibt als Geschäfts-E2E getrennt."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_queue.ActualUpdateQueueCases."
                    "test_failure_classification_and_lost_worker_lease_preserve_unauthorized_state",
                    "cases": 4,
                },
            ]
        },
    },
}
