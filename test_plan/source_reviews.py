from test_plan.access_source_reviews import reviews as access_reviews
from test_plan.billing_source_reviews import reviews as billing_reviews
from test_plan.e2e_guard_source_reviews import reviews as e2e_guard_reviews
from test_plan.e2e_history_source_reviews import reviews as e2e_history_reviews
from test_plan.e2e_version_source_reviews import reviews as e2e_version_reviews
from test_plan.form_feedback_source_reviews import reviews as form_feedback_reviews
from test_plan.freelancer_statistics_source_reviews import reviews as freelancer_statistics_reviews
from test_plan.hosting_artifact_source_reviews import reviews as hosting_artifact_reviews
from test_plan.hosting_overview_source_reviews import reviews as hosting_overview_reviews
from test_plan.job_inventory_source_reviews import reviews as job_inventory_reviews
from test_plan.lead_evidence_source_reviews import reviews as lead_evidence_reviews
from test_plan.lead_progress_source_reviews import reviews as lead_progress_reviews
from test_plan.payment_inventory_source_reviews import reviews as payment_inventory_reviews
from test_plan.payment_source_reviews import reviews as payment_reviews
from test_plan.recovery_source_reviews import reviews as recovery_reviews
from test_plan.retirement_workflow_source_reviews import reviews as retirement_workflow_reviews
from test_plan.unit_history_source_reviews import reviews as unit_history_reviews
from test_plan.update_content_source_reviews import reviews as update_content_reviews
from test_plan.update_queue_source_reviews import reviews as update_queue_reviews
from test_plan.website_phase_source_reviews import reviews as website_phase_reviews

dns_hashes = {
    "app/domain_dns.py": "dbb1a6767a915a1084e74476997c61ed941ea48018a7fdf80d7c55887d1e45c4",
    "app/test_cases/domain_dns.py": "0b39501d2f43d499bf425ff71bd7db12a02fab4cd980a7842855bf6ff772bb1d",
}

reviews = {
    **access_reviews,
    **billing_reviews,
    **e2e_guard_reviews,
    **e2e_history_reviews,
    **e2e_version_reviews,
    **form_feedback_reviews,
    **freelancer_statistics_reviews,
    **hosting_artifact_reviews,
    **hosting_overview_reviews,
    **job_inventory_reviews,
    **lead_evidence_reviews,
    **lead_progress_reviews,
    **payment_reviews,
    **payment_inventory_reviews,
    **recovery_reviews,
    **retirement_workflow_reviews,
    **unit_history_reviews,
    **update_content_reviews,
    **update_queue_reviews,
    **website_phase_reviews,
    ("dashboard-base", "app/domain_dns.py", "lookup_domain"): {
        "hashes": dns_hashes,
        "reason": "A/AAAA/TXT qualifiziert; TXT-Teile verbinden, fehlende Einträge von Fehlern unterscheiden und Teilantworten verwerfen.",
        "limits": ["Externe Resolverantworten sind kontrolliert; echte öffentliche DNS-Verbreitung bleibt Teil der E2E-Abnahme in Karte81."],
        "evidence": {
            "unit": [
                {"id": "domain-dns-lookup-reads-fully-qualified-records-and-joins-only-matching-txt-chunks", "cases": 1},
                {"id": "domain-dns-lookup-distinguishes-absent-records-from-resolver-failure", "cases": 6},
                {"id": "domain-dns-lookup-rejects-partial-answers-after-timeout-transport-or-invalid-response", "cases": 12},
            ]
        },
    },
    ("dashboard-base", "app/domain_dns.py", "inspect_domain_dns"): {
        "hashes": dns_hashes,
        "reason": "Zwei reale Threads, erlaubte IPv4-Teilmenge und normalisierte IPv6-Ziele; Besitz, Verfügbarkeit und Fehler getrennt prüfen.",
        "limits": ["Tatsächliche Resolverdienste sind kontrollierte Grenzen; DNS-Verbreitung und produktive TLS-Kette bleiben in Karte81 offen."],
        "evidence": {
            "unit": [
                {"id": "domain-dns-inspection-uses-two-actual-threads-and-requires-complete-allowed-targets-and-owner", "cases": 1},
                {"id": "domain-dns-inspection-keeps-unavailable-wrong-addresses-and-missing-owner-as-distinct-failures", "cases": 6},
                {"id": "domain-dns-inspection-rejects-invalid-configuration-before-any-resolver-operation", "cases": 10},
            ]
        },
    },
    ("dashboard-base", "app/domain_state.py", "current_domain_dns"): {
        "hashes": {
            "app/domain_state.py": "3c95e8e1828fd6f84a241512445771f84786271665f152019d2c304db093c437",
            "app/test_cases/domain_dns_values.py": "11eb9cbe7d71ae2ad210a246c6e68760e84233174f300884008169b8133ceab6",
        },
        "reason": "Echte Datetime-Arithmetik; eine Stunde und fünf Sekunden Zukunft jeweils ±1 Mikrosekunde sowie fehlende/falsche Zustände.",
        "limits": ["Uhr und Datenobjekt sind isoliert; tatsächliche Datenbank-/Freigabeabläufe werden separat als Integration geprüft."],
        "evidence": {
            "unit": [
                {"id": "domain-domain-dns-freshness-has-exact-one-hour-and-five-second-future-boundaries", "cases": 11},
            ]
        },
    },
}
