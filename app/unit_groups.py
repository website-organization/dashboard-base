from app.test_cases.agent_boundaries import AgentBoundaryCases
from app.test_cases.bank_values import BankValueCases
from app.test_cases.bank_xml import BankXmlCases
from app.test_cases.billing_validation import BillingValidationCases
from app.test_cases.domain_identity import DomainIdentityCases
from app.test_cases.frontend import FrontendCases
from app.test_cases.hosting_rules import HostingRuleCases
from app.test_cases.job_rules import JobRuleCases
from app.test_cases.money_properties import MoneyProperties

groups = [
    ("billing", "Preise und Rechnungssteller", [BillingValidationCases, MoneyProperties]),
    ("bank", "Bankdaten und Kontozuordnung", [BankValueCases, BankXmlCases]),
    ("agent", "Agentenantwort und Dateigrenzen", [AgentBoundaryCases]),
    ("identity", "Domain und unveränderliche Kundenannahme", [DomainIdentityCases]),
    ("jobs", "Aufträge und sichere Wiederholungen", [JobRuleCases]),
    ("hosting", "Gemessene Hostingkapazität", [HostingRuleCases]),
    ("frontend", "Frontend-Logik und API-Transport", [FrontendCases]),
]

test_names = {
    "booked_and_empty_configured_account": "Gebuchte Umsätze und leeres eindeutig zugeordnetes Konto",
    "unbooked_and_pending_not_imported": "Vormerkungen und ausstehende Buchungen ausschließen",
    "invalid_transaction_and_date_window": "Buchungen außerhalb des Abrufzeitraums abweisen",
    "invalid_account_and_transaction_structures": "Eindeutige Konto- und Buchungsstruktur erzwingen",
    "xml_entities_and_malformed_input_rejected": "XML-Entitäten und ungültige Umsatzdateien abweisen",
    "transaction_and_reference_size_limits": "Buchungsanzahl und Verwendungszweck begrenzen",
    "client_bodies": "JSON, eindeutige Test-IDs und FormData korrekt übertragen",
    "client_responses": "Antworttypen und API-Fehler korrekt verarbeiten",
    "frontend_formatting": "Messwerte und Hostingzustände eindeutig darstellen",
    "calendar_ranges": "Zeiträume, Schaltjahre und Kalenderwochen berechnen",
    "all_field_length_boundaries": "Längengrenzen aller Rechnungsstellerfelder",
    "missing_extra_and_wrong_container": "Fehlende und zusätzliche Rechnungsstellerfelder",
    "field_types_encoding_and_controls": "Falsche Typen, Unicode und Steuerzeichen",
    "version_and_boolean_types": "Versionsnummer und Umsatzsteuerschalter",
    "required_operator_and_normalization": "Pflichtangaben und unveränderte Eingabedaten",
    "country_and_email_format": "Ländercodes und E-Mail-Format",
    "tax_boundary_and_missing_fields": "Steuergrenzen und fehlende Rechnungsangaben",
    "pricing_invariants": "Preisberechnung über deterministische Eingabeklassen",
    "rounding_at_half_cent": "Kaufmännisches Runden an der Cent-Grenze",
    "missing_tax_configuration": "Unvollständige Steuerkonfiguration",
    "exact_amounts_and_currencies": "Exakte Bankbeträge und Währungen",
    "ambiguous_or_overflow_amounts": "Uneindeutige Bankbeträge und Überläufe",
    "fractional_cent_round_trip": "Cent-Beträge ohne Genauigkeitsverlust einlesen",
    "calendar_boundaries": "Buchungsdatum und Schaltjahrgrenzen",
    "unique_xml_variables": "Eindeutige Bankfelder ohne verschachtelte Werte",
    "account_binding": "Bankdaten an das konfigurierte Konto binden",
    "statement_identity_ignores_source_order_only": "Buchungsidentität und unveränderte Originaldaten",
    "slug_format_and_length": "Website-Slug und zulässige Länge",
    "paths_cannot_escape_or_change_tooling": "Dateipfade und Build-Konfiguration schützen",
    "text_line_character_and_utf8_boundaries": "Textlängen, Zeilen und UTF-8-Grenzen",
    "change_conflicts_and_count_limits": "Widersprüchliche Änderungen und Dateianzahl",
    "scope_and_input_immutability": "Website-Bereich und unveränderte Agentenantwort",
    "portal_question_cannot_include_mutations": "Rückfragen ohne unbestätigte Änderungen",
    "customer_code_character_classes": "Zeichenklassen der Kundenkennung",
    "public_domain_normalization": "Öffentliche Domains und IDN-Normalisierung",
    "domain_internal_url_ip_and_size_rejected": "Interne Domains, URLs und IP-Adressen abweisen",
    "acceptance_digest_binds_every_identity": "Kundenannahme an Kunde, Build und Paket binden",
    "build_checks_distinguish_initial_and_update": "Pflichtprüfungen für Erstellung und Änderung",
    "publication_matching_prefers_source_tree": "Freigabe an die passende Quellversion binden",
    "failed_jobs_are_also_history": "Fehlgeschlagene Aufträge im Verlauf behalten",
    "retry_rejects_active_test_unknown_and_invalid_context": "Unsichere und aktive Neustarts abweisen",
    "build_retry_preserves_published_and_generated_work": "Erzeugte Website-Ergebnisse beim Neustart erhalten",
    "wait_and_failure_descriptions": "Wartezustände und bewussten Abbruch unterscheiden",
    "preview_and_dashboard_excluded": "Vorschauen vom Kundenhosting ausschließen",
    "reservation_size_boundaries": "Gemessene Paketgröße und Reservierungsgrenzen",
    "capacity_storage_and_reserve_invariants": "Paket und Speicherreserve ohne Überbuchung prüfen",
    "cpu_memory_network_exact_admission_boundaries": "Exakte CPU-, RAM- und Netzwerkgrenzen",
    "unknown_fault_and_transient_busy_reject_publication": "Unbekannte Messungen und Störungen sperren",
    "warning_stop_and_spike_are_distinct": "Kaufvorbereitung, Erschöpfung und Lastspitze unterscheiden",
    "recovery_requires_hysteresis_and_all_reserves": "Entwarnung erst nach stabiler Erholung",
    "ranking_uses_limiting_resource_then_storage": "Server nach tatsächlich begrenzender Ressource wählen",
    "operating_reserve_and_nearest_rank_percentile": "Betriebspuffer und Perzentilberechnung",
}
