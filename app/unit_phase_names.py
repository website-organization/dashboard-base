phase_test_names = {
    "unclosed_css_does_not_start_a_repair_loop_during_implementation": "CSS-Befunde erst in der gemeinsamen Prüfphase bearbeiten",
    "invalid_batch_styles_and_missing_stylesheets_are_retained_for_the_unified_checks": "Defekte Styles für die gemeinsame Prüfung erhalten",
    "file_limit_findings_preserve_the_batch_and_retry_only_failed_pages_in_the_next_round": (
        "Fehlgeschlagene Abschnitte in der Folgeschleife korrigieren"
    ),
    "all_failed_batches_are_recorded_without_a_local_repair_loop_or_discarding_existing_files": (
        "Alle Abschnittsfehler ohne lokale Korrekturschleife sammeln"
    ),
    "missing_entry_is_left_for_the_unified_checks_without_repeating_implementation": "Fehlende Einstiegsseite in der gemeinsamen Prüfung feststellen",
    "empty_later_section_preserves_earlier_pages_and_does_not_trigger_local_repair": "Leere Folgeabschnitte ohne Verlust früherer Seiten erhalten",
    "failed_initial_section_is_recorded_while_later_sections_still_generate": "Nach fehlerhaftem Startabschnitt weitere Seiten erzeugen",
    "invalid_file_output_returns_bounded_feedback_without_an_internal_retry_or_applying_files": (
        "Ungültige Ausgabe ohne internen Wiederholungsversuch melden"
    ),
    "output_limit_records_failed_scope_and_continues_remaining_batches_without_local_splitting": (
        "Ausgabelimit sammeln und übrige Abschnitte weiter erzeugen"
    ),
    "single_page_output_limits_are_recorded_once_per_page_without_an_internal_retry_loop": "Ausgabelimit pro Seite ohne lokale Wiederholung erfassen",
    "invalid_candidate_feedback_keeps_own_templates_and_omits_linked_or_oversized_files": "Fehlgeschlagenen Entwurf begrenzt zurückgeben",
    "only_approved_pending_image_downloads_can_wait_and_the_final_media_check_still_requires_actual_files": (
        "Nur vorgesehene Medienabrufe bis zur vollständigen Dateiprüfung aufschieben"
    ),
    "browser_failure_reasons_are_bounded_codes_and_never_include_untrusted_exception_messages": "Browserfehler ohne private Diagnosen erhalten",
    "original_publication_age_survives_update_and_legacy_migration_uses_earliest_actual_release": "Erstes Veröffentlichungsdatum dauerhaft erhalten",
    "first_publication_marker_rejects_corruption_and_links_without_overwriting_existing_date": "Veröffentlichungsdatum unverändert validieren",
    "pinned_shared_website_source_rejects_missing_altered_foreign_and_linked_files_before_loading": "Fest versionierte Website-Testquelle prüfen",
    "shared_website_slug_classes_reject_path_or_command_characters_before_storage_access": "Website-Slugs vor Dateizugriff prüfen",
    "shared_artifact_digest_binds_exact_file_bytes_and_rejects_missing_entry_and_symlinks": "Website-Artefakte an unveränderte Dateien binden",
    "shared_publication_record_rejects_wrong_identity_types_and_size_boundary_without_changing_artifact": "Releasebelege eindeutig validieren",
    "shared_active_release_requires_exact_managed_link_and_retains_version_identity": "Aktiven Website-Release eindeutig zuordnen",
    "new_video_evidence_version_is_exact_and_legacy_reports_never_gain_video_coverage": "Video-Prüfvertrag neuer und alter Läufe eindeutig erhalten",
    "updated_website_cannot_pass_without_actual_video_upload_integrity_and_playback_evidence": (
        "Video-Nachweise vor grünem Website-Ergebnis verlangen"
    ),
    "domain_failure_image_is_admin_report_evidence_and_never_a_successful_or_foreign_operation_image": (
        "Domain-Fehlerbild ausschließlich dem fehlgeschlagenen eigenen Schritt zuordnen"
    ),
    "entered_phase_waits_before_first_execution_and_total_duration_includes_actual_queue_time": "Phasenwartezeit vor dem ersten Prüfaufruf mitmessen",
    "queue_replay_preserves_pending_active_and_terminal_evidence_and_rejects_overlapping_other_phase": (
        "Phaseneintritt ohne doppelte Zeitnachweise erhalten"
    ),
    "unexecuted_queued_phase_can_stop_with_reason_but_never_claim_success_or_cleanup_retry": "Noch nicht ausgeführte Phase wahrheitsgemäß abbrechen",
    "ready_configuration_is_readonly_and_does_not_create_runner_directory_or_invoke_provider": (
        "Startkonfiguration ohne Schreib- oder Provideraufruf prüfen"
    ),
    "missing_runtime_prerequisites_report_specific_safe_reason_without_secret_values": "Fehlende Zugänge vor Start ohne Geheimnisse benennen",
    "runtime_files_require_actual_readable_bounded_regular_file_and_private_owner_permissions": (
        "Reguläre begrenzte Laufzeitdateien und Rechte prüfen"
    ),
    "runner_directory_checks_existing_owner_and_creatable_parent_without_creating_paths": "Runner-Verzeichnis lesend auf Vorbereitbarkeit prüfen",
    "runtime_git_authentication_rejects_incomplete_conflicting_or_wrong_repository_without_emitting_token": "Git- und Publisherkonfiguration prüfen",
    "independent_website_plans_have_own_setup_acceptance_cleanup_and_no_payment_or_live_dependency": "Kurze Website-Abläufe unabhängig vorbereiten",
    "selected_website_successor_keeps_original_action_contract_and_skips_only_unselected_phases": (
        "Ausgewählte Phasen ohne fremden Folgeschritt ausführen"
    ),
    "short_website_completion_requires_exact_selected_owned_evidence_without_retrofitting_full_flow": (
        "Kurze Website-Abläufe nur mit eigenen Nachweisen abschließen"
    ),
    "phase_completion_requires_all_actual_owned_results_and_preserves_existing_failure": "Grünes Ergebnis nur nach allen eigenen Phasennachweisen",
    "phase_timestamps_require_actual_timezone_and_known_measurement_version": "Phasenzeitpunkte und Nachweisfassung eindeutig prüfen",
    "phase_plan_has_exact_owned_site_steps_and_explicit_mock_boundaries": "Eigene Website-Schritte und Mock-Ausnahmen zuordnen",
    "phase_entry_shape_rejects_corrupted_timing_counters_and_multiple_active_steps": "Fehlerhafte Zeitnachweise und parallele Phasen abweisen",
    "phase_list_limit_and_terminal_clock_reversal_never_fabricate_duration": "Phasenmenge und rückwärts gestellte Uhr ohne erfundene Dauer prüfen",
    "phase_wait_and_resume_preserve_actual_first_start_and_original_entries": "Wartezeit und Wiederaufnahme am ursprünglichen Phasenstart messen",
    "phase_failure_keeps_earlier_result_and_never_invents_unstarted_success": "Phasenfehler ohne Verlust früherer Ergebnisse erhalten",
    "cleanup_retry_retains_first_start_errors_and_single_terminal_result": "Bereinigungswiederholung mit ursprünglichem Start und Fehlern erhalten",
    "phase_duration_millisecond_neighbors_and_backward_clock_are_exact": "Millisekundengrenzen und Uhrkorrekturen exakt messen",
    "phase_transitions_reject_unknown_states_and_overlapping_own_execution": "Ungültige Phasenwechsel und überlappende Ausführung abweisen",
    "phase_history_distinguishes_unknown_legacy_from_actual_unstarted_plan": "Alte unbekannte und neue noch nicht ausgeführte Phasen unterscheiden",
    "phase_records_keep_actual_order_modes_and_failure_without_future_success": "Phasenreihenfolge, Mock-Anteile und Fehler wahrheitsgemäß lesen",
    "corrupted_or_foreign_phase_evidence_is_unknown_instead_of_false_pass": "Beschädigte oder fremde Phasen nicht als bestanden darstellen",
}
