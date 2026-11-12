job_inventory_hashes = {
    "app/job_context.py": "ffa305c366dc19b1f7485c09fc5ec3113c380bd7538f368b72f498adce934618",
    "integration/job_inventory.py": "168599b4b4b5424705333ca459c89dc3c48b58692ed03e6f2fb7cd399b862d38",
}

job_inventory_evidence = {
    "integration": [
        {
            "id": "integration.job_inventory.ActualJobInventoryCases."
            "test_actual_owner_joins_and_related_workflows_remain_scoped_to_exact_customer_and_build",
            "cases": 16,
        },
        {
            "id": "integration.job_inventory.ActualJobInventoryCases."
            "test_conflicting_health_payload_owner_never_duplicates_or_breaks_existing_job_report",
            "cases": 1,
        },
    ]
}

reviews = {
    ("dashboard-base", "app/job_context.py", "payload_owner"): {
        "hashes": job_inventory_hashes,
        "reason": "Tatsächliche SQL-Ergebnisse der jeweiligen Build-/Update-/Bestellungs-/Rechnungsreferenz einschließlich fehlender Referenz.",
        "limits": ["SQL-Eigentümerauflösung erzeugt keine Berechtigung; tatsächliche Admin-Routengrenzen sind im selben API-Fall geprüft."],
        "evidence": job_inventory_evidence,
    },
    ("dashboard-base", "app/job_context.py", "job_query"): {
        "hashes": job_inventory_hashes,
        "reason": "Alle relevanten SQL-CASE-Arme anhand echter16 Aufträge prüfen; widersprüchliche Health-ID darf keine zweite Zeile erzeugen.",
        "limits": ["Geprüft sind tatsächliche Abfrageergebnisse, nicht nur ausgeführte Python-Konstruktion; Queueübergänge bleiben separat."],
        "evidence": job_inventory_evidence,
    },
    ("dashboard-base", "app/job_context.py", "related_jobs"): {
        "hashes": job_inventory_hashes,
        "reason": "Initial-/Update-/Rechnungsgruppen sowie einzelne Vorschau-/Systemjobs enthalten genau eigene zugehörige Jobkennungen.",
        "limits": ["Zusammengehörigkeit ist eine lesende Berichtsregel; es werden keine Folgejobs geplant, neu gestartet oder veröffentlicht."],
        "evidence": job_inventory_evidence,
    },
}
