bank_test_names = {
    "bank_configuration_normalizes_owned_private_paths_and_preserves_input": "Bankkonfiguration aus eigenen geschützten Dateien lesen",
    "bank_configuration_identifier_interval_and_date_have_exact_boundaries": "Bankkennung, Abrufintervall und Startdatum exakt begrenzen",
    "bank_configuration_rejects_invalid_shape_iban_paths_and_foreign_directory": "Fremde und ungültige Bankkonfiguration abweisen",
    "bank_configuration_private_files_have_bounded_size_and_no_unsafe_permissions": "Bankdateien und Verzeichnisrechte prüfen",
    "bank_configuration_missing_unreadable_or_malformed_source_fails_without_credentials": "Fehlende Bankkonfiguration sicher abweisen",
    "bank_child_requires_pinned_versions_and_excludes_pin_from_initial_probe": "Bankwerkzeug an geprüfte Version und private Umgebung binden",
    "bank_child_maps_explicit_authorization_codes_and_hides_diagnostics": "Bankfreigabe von Providerfehlern ohne Geheimnisausgabe unterscheiden",
    "bank_child_timeout_interrupt_and_os_failure_clean_up_only_own_process": "Eigenen Bankprozess bei Fehler oder Abbruch beenden",
    "bank_statements_bind_account_and_exact_dates_to_private_temporary_export": "Umsatzdatei an Konto, Zeitraum und privaten Export binden",
    "bank_statements_foreign_or_ambiguous_account_never_requests_transactions": "Fremde oder mehrdeutige Konten vor Umsatzabruf abweisen",
    "bank_statements_missing_oversized_or_failed_export_cleans_all_temporary_paths": "Fehlerhafte Umsatzexporte vollständig bereinigen",
}
