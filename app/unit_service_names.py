from app.unit_artifact_names import artifact_test_names
from app.unit_e2e_names import e2e_test_names
from app.unit_phase_names import phase_test_names
from app.unit_retirement_names import retirement_test_names
from app.unit_version_names import version_test_names

service_test_names = {
    "build_steps_preserve_timestamps_and_restart_attempts_without_approving_unperformed_work": (
        "Auftragsschritte und Versuche erhalten, ungeprüfte Arbeit offenlassen"
    ),
    "unconfigured_sampler_creates_no_thread_and_never_reads_hosting_files": "Hosting-Messwertübernahme ohne Konfiguration nicht starten",
    "sampling_uses_own_application_context_and_releases_it_after_collector_failure": "Messwertkontext auch nach Datenbankfehler freigeben",
    "sampler_runs_on_distinct_daemon_thread_and_retries_after_error_without_private_diagnostics": (
        "Messwertübernahme unabhängig und begrenzt wiederholen"
    ),
    **artifact_test_names,
    **e2e_test_names,
    **phase_test_names,
    **retirement_test_names,
    **version_test_names,
    "stored_mail_body_decodes_declared_charset_and_recovers_unknown_or_broken_encoding": "Gespeicherten Mailtext nach Zeichensatz lesen",
    "stored_mail_html_preview_keeps_text_and_discards_script_and_style_content": "Gespeicherte HTML-Mail als sicheren Text anzeigen",
    "worker_bootstrap_without_service_configuration_starts_only_own_job_loop": "Worker ohne Dienstzugänge isoliert starten",
    "worker_bootstrap_schedules_all_configured_services_in_their_own_application_context": "Worker-Dienste im eigenen Anwendungskontext planen",
    "worker_bootstrap_scheduler_failure_uses_exact_backoff_without_stalling_other_job_processing": "Worker-Planung nach Fehler begrenzt wiederholen",
    "gmail_configuration_requires_all_nonempty_fields_and_declared_read_compose_scopes": "Gmail-Konfiguration an Felder und Rechte binden",
    "gmail_configuration_private_files_have_exact_byte_limit_and_safe_permissions": "Gmail-Dateigröße und Zugriffsrechte exakt prüfen",
    "gmail_missing_malformed_or_non_object_configuration_fails_without_returning_credentials": "Ungültige Gmail-Konfiguration sicher abweisen",
    "git_credentials_are_released_only_for_exact_repository_host_protocol_and_user": "Git-Zugang nur dem erlaubten Repository geben",
    "git_credentials_require_owned_private_regular_file_without_links_or_oversized_content": "Eigene geschützte Git-Zugangsdatei verlangen",
    "git_credential_username_token_shapes_and_exact_length_boundaries": "Git-Benutzer und Tokenform exakt begrenzen",
    "git_environment_quotes_credential_paths_and_disables_redirects_without_mutating_caller": "Git-Helfer sicher an Repository und Pfad binden",
    "incoming_mail_prefers_plain_body_and_extracts_only_bounded_current_or_legacy_identifiers": "Mailtext und Kundenkennungen eindeutig lesen",
    "incoming_html_ignores_hidden_subtrees_and_keeps_permitted_links_without_active_content": "Sichtbaren Mailtext mit erlaubten Verweisen erfassen",
    "incoming_automatic_bulk_list_and_report_messages_are_ignored_before_customer_matching": "Automatische Nachrichten nicht Kunden zuordnen",
    "incoming_headers_sender_and_character_content_fail_closed": "Ungültige Mailköpfe, Absender und Steuerzeichen abweisen",
    "incoming_raw_and_combined_text_sizes_have_exact_independent_limits": "Rohe Mailbytes und sichtbaren Text exakt begrenzen",
    "incoming_mime_part_count_includes_root_and_body_at_exact_limit": "Alle MIME-Bestandteile zur Mengengrenze zählen",
    "incoming_unique_identifier_limit_is_exact_and_repetition_does_not_create_ambiguity": "Eindeutige Kundenkennungen ohne Wiederholungen begrenzen",
}
