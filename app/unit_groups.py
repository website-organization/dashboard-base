from app.test_cases.access_boundaries import AccessBoundaryCases
from app.test_cases.agent_boundaries import AgentBoundaryCases
from app.test_cases.bank_values import BankValueCases
from app.test_cases.bank_xml import BankXmlCases
from app.test_cases.billing_validation import BillingValidationCases
from app.test_cases.controller_artifacts import ControllerArtifactCases
from app.test_cases.controller_capacity import ControllerCapacityCases
from app.test_cases.controller_metrics import ControllerMetricCases
from app.test_cases.controller_registry import ControllerRegistryCases
from app.test_cases.controller_routes import ControllerRouteCases
from app.test_cases.domain_identity import DomainIdentityCases
from app.test_cases.domain_protocol import DomainProtocolCases
from app.test_cases.frontend import FrontendCases
from app.test_cases.hosting_rules import HostingRuleCases
from app.test_cases.job_rules import JobRuleCases
from app.test_cases.media_processes import MediaProcessCases
from app.test_cases.media_report_protocol import MediaReportProtocolCases
from app.test_cases.money_properties import MoneyProperties
from app.test_cases.payment_rules import PaymentRuleCases
from app.test_cases.portal_uploads import PortalUploadCases
from app.test_cases.portal_values import PortalValueCases
from app.test_cases.report_integrity import ReportIntegrityCases
from app.unit_portal_names import portal_test_names

groups = [
    ("billing", "Preise und Rechnungssteller", [BillingValidationCases, MoneyProperties]),
    ("bank", "Bankdaten und Kontozuordnung", [BankValueCases, BankXmlCases]),
    ("agent", "Agentenantwort und Dateigrenzen", [AgentBoundaryCases]),
    ("identity", "Domain und unveränderliche Kundenannahme", [DomainIdentityCases]),
    ("domain", "Domainvorgaben und signierte Bestätigungen", [DomainProtocolCases]),
    ("jobs", "Aufträge und sichere Wiederholungen", [JobRuleCases]),
    ("hosting", "Gemessene Hostingkapazität", [HostingRuleCases]),
    ("frontend", "Frontend-Logik und API-Transport", [FrontendCases]),
    ("access", "Sitzung, CSRF und Anfragevalidierung", [AccessBoundaryCases]),
    ("payments", "Zahlungszuordnung und Erstattungen", [PaymentRuleCases]),
    ("reports", "Vollständigkeit und Isolation der Testberichte", [ReportIntegrityCases]),
    ("portal", "Änderungstexte und tatsächliche Dateianhänge", [PortalValueCases, PortalUploadCases]),
    ("media", "Medienprozesse und Fehlergrenzen", [MediaProcessCases, MediaReportProtocolCases]),
    (
        "controller",
        "Eigener Hosting-Controller und Veröffentlichungsgrenzen",
        [ControllerRegistryCases, ControllerCapacityCases, ControllerArtifactCases, ControllerMetricCases, ControllerRouteCases],
    ),
]

test_names = {
    "website_deadlines": "Vorschaufristen an exakten Stunden- und Tagesgrenzen anzeigen",
    "job_times": "Auftragsdauer und Berliner Zeitangaben ohne ungültige Werte anzeigen",
    "health_descriptions": "Ungeprüfte, fehlgeschlagene und veraltete Website-Prüfungen unterscheiden",
    "upload_boundaries": "Dateianzahl und einzelne sowie gesamte Uploadgröße begrenzen",
    "payment_descriptions": "Zahlungszustand, Rückbuchung und Überzahlung vollständig erklären",
    "customer_stage_rules": "Kundenphasen mit passenden Bearbeitungs- und Freigabefeldern darstellen",
    "preview_ingress_accepts_only_dns_slugs_and_preview_host": "Vorschau-Routen an gültigen Slug und Vorschau-Domain binden",
    "preview_tree_requires_pinned_local_release": "Vorschau nur aus eindeutigem lokalem Release veröffentlichen",
    "preview_reconciliation_preserves_foreign_resources_and_is_idempotent": "Vorschau-Routen ohne fremde Ressourcen und Doppeländerungen abgleichen",
    "domain_status_rejects_stale_conflicting_and_removed_generation": "Veraltete oder widersprüchliche Domainstände abweisen",
    "owned_route_files_are_atomic_idempotent_and_reject_links": "Eigene Routingdatei atomar und ohne Verknüpfungen führen",
    "artifact_identity_and_exact_version_boundaries": "Artefaktkennung und exakte Versionsgrenzen prüfen",
    "extract_and_existing_verification_preserve_exact_files": "Freigegebenes Archiv unverändert übernehmen und wiedererkennen",
    "archive_traversal_links_special_files_and_duplicates_rejected_before_writes": "Unsichere Archivpfade und Dateitypen vor dem Schreiben abweisen",
    "archive_checksum_and_compressed_size_limit_reject_without_extraction": "Archivprüfsumme und Paketgrößenlimit vor dem Entpacken prüfen",
    "archive_rejects_wrong_release_identity_and_empty_entry_page": "Fremde Veröffentlichungsnachweise und leere Startseite abweisen",
    "tree_manifest_rejects_linked_roots_and_nonregular_entries": "Produktive Dateibäume ohne Links oder Spezialdateien verlangen",
    "publication_directory_permissions_checked_before_mutation": "Verzeichnisrechte vor der Veröffentlichungsfreigabe vollständig prüfen",
    "request_window_percentile_errors_and_time_boundaries": "Messfenster, Fehlerquote und Antwortzeit-Perzentil exakt berechnen",
    "invalid_measurement_never_becomes_zero_traffic": "Ungültige Messung von tatsächlich fehlendem Verkehr unterscheiden",
    "missing_log_and_genuine_empty_window_differ": "Fehlende Protokolle nicht als leeres gültiges Messfenster behandeln",
    "truncated_log_requires_evidence_covering_full_window": "Bei gekürztem Protokoll vollständiges Messfenster nachweisen",
    "registry_versions_and_inactive_routes": "Domainregister-Versionen und deaktivierte Routen lesen",
    "registry_rejects_invalid_types_and_publication_bindings": "Ungültige Vorgaben und widersprüchliche Veröffentlichungsbindung abweisen",
    "registry_paths_modes_json_and_exact_size_limit": "Registerpfade, Dateitypen, JSON und Größenbegrenzung schützen",
    "registry_duplicate_host_owner_and_ingress_name": "Doppelte Domains und mehrdeutige Routeneigentümer verhindern",
    "public_hostname_and_preview_domains_remain_separate": "Kundendomains von Vorschauen und internen Adressen trennen",
    "record_digest_is_canonical_and_binds_every_field": "Domainnachweis an vollständige kanonische Vorgabe binden",
    "capacity_schema_types_policy_and_artifact_boundaries": "Kapazitätsfreigabe, Typen und Paketgrenzen prüfen",
    "storage_exact_headroom_recovery_and_activation_boundaries": "Tatsächlichen Speicherpuffer vor Übernahme und Aktivierung prüfen",
    "authorization_requires_current_response_and_closes_connection": "Aktuelle Freigabe ohne offene Netzwerkverbindung nachweisen",
    "parameter_failures_and_partial_success_remain_visible": "Fehlgeschlagene Eingabefälle sichtbar erhalten",
    "skip_setup_teardown_and_expected_failures_never_pass": "Auslassungen und unvollständige Prüfungen niemals grün melden",
    "group_completion_requires_every_selected_check": "Bereich erst bei vollständig geprüfter Auswahl erfolgreich melden",
    "child_report_rejects_incomplete_or_forged_success": "Unvollständige Prozessberichte und falsche Erfolgsmeldungen abweisen",
    "child_failure_timing_and_configuration_boundary": "Prozessfehler mit Laufzeit und ohne Dienstzugänge ausweisen",
    "safe_methods_and_anonymous_login": "Sichere Methoden und anonyme Anmeldung unterscheiden",
    "origin_requires_exact_scheme_host_and_port": "Fremde Herkunft einschließlich Port und Protokoll abweisen",
    "authenticated_csrf_invalid_and_non_ascii": "Falsche und nicht-ASCII-CSRF-Tokens sicher abweisen",
    "authenticated_session_requires_nonempty_csrf": "Angemeldete Sitzung ohne gültigen CSRF-Wert abweisen",
    "customer_form_has_own_csrf_and_still_checks_origin": "Kundenformular mit eigener CSRF-Prüfung und Herkunftsschutz",
    "portal_token_stable_in_session_and_header_or_form": "Portalschutz über Header oder Formular erhalten",
    "json_body_container_and_unknown_fields": "Ungültige JSON-Anfragen und zusätzliche Felder abweisen",
    "payment_status_combinations": "Zugeordnete, ignorierte und erstattete Zahlungen unterscheiden",
    "assignment_idempotency_and_immutable_bank_values": "Zuordnung ohne Veränderung der Bankwerte wiederholen",
    "matching_rejects_ambiguous_missing_and_foreign_currency_before_lookup": "Uneindeutige Referenzen und falsche Währung ausschließen",
    "refund_link_requires_amount_counterparty_and_order": "Erstattung an Betrag, Gegenkonto und Buchungsfolge binden",
    "refund_ambiguity_explicit_choice_and_no_double_use": "Mehrdeutige und doppelte Erstattungszuordnung verhindern",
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
    **portal_test_names,
}
