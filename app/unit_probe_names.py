probe_test_names = {
    "source_child_preserves_complete_page_result_and_forwards_only_bounded_request_and_tls_environment": "Quellprozess und TLS-Umgebung begrenzen",
    "source_child_rejects_malformed_or_incomplete_snapshot_instead_of_persisting_partial_source": "Unvollständige Quellprozess-Antworten abweisen",
    "source_child_output_page_count_and_input_deadline_have_exact_independent_limits": "Quellprozess nach Bytes, Seiten und Zeit begrenzen",
    "source_child_timeout_and_interrupt_kill_only_own_process_group_and_wait_before_return": "Eigenen Quellprozess bei Zeitlimit und Abbruch beenden",
    "health_child_preserves_complete_result_and_keeps_authorization_only_in_private_child_request": "Prüfzugang nur dem eigenen Prozess übergeben",
    "health_child_malformed_status_failures_and_responses_never_raise_or_become_false_success": "Defekte Healthantwort ohne Scheinerfolg ablehnen",
    "health_child_rejects_malformed_probe_fields_without_persisting_invalid_result": "Ungültige Health-Probeantworten sicher abweisen",
    "health_child_output_deadline_authorization_and_anonymous_status_have_exact_limits": "Healthprozess nach Antwort, Zeit und Eingaben begrenzen",
    "health_child_timeout_returns_explicit_failure_and_interrupt_kills_only_own_process_group": "Healthzeitlimit und Prozessabbruch unterscheiden",
}
