from app.unit_assessment_document_names import assessment_document_test_names

presentation_test_names = {
    **assessment_document_test_names,
    "short_presentation_keeps_one_exact_original_and_target_call_without_partition_receipts": "Kurze Bildprüfung unverändert vollständig ausführen",
    "long_presentation_covers_every_actual_image_with_overlap_and_preserves_last_negative_evidence": (
        "Alle Bildgruppen mit negativen Befunden erhalten"
    ),
    "missing_reordered_changed_or_forged_parts_and_different_image_bytes_cannot_approve_the_whole_page": (
        "Unvollständige Bildteilfreigaben abweisen"
    ),
}
