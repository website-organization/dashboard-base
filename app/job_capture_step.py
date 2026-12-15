from app.website_pipeline_phases import phase_label

capture_action_labels = {
    "source_capture": "Unterseiten, Dateien und Browseransichten erfassen",
    "original_inputs": "Originalbestand zusammenführen",
    "original_resources": "Originaldateien sichern",
    "original_map_backups": "Kartendaten sichern",
    "original_booklets": "Verknüpfte Dokumente erfassen",
    "original_booklet_browser": "Dokumentansichten erfassen",
    "original_model_documents": "Eingebettete Medienseiten erfassen",
    "original_model_assets": "Zugehörige Mediendateien sichern",
    "original_model_labels": "Medienbeschriftungen erfassen",
    "original_model_browser": "Eingebettete Medien im Browser erfassen",
    "original_browser": "Originalseiten und Bedienzustände erfassen",
    "original_maps": "Kartenbedienung erfassen",
    "original_catalogue": "Originalbestand mit Herkunftsbelegen zuordnen",
    "original_information": "Informationen aus Bildern erfassen",
    "original_downloads": "PDFs und Downloads sichern",
}


def pipeline_step_description(review, index):
    pipeline = review["pipeline"]
    label = phase_label(pipeline, index)
    if index == 0 and label == "Erfassung":
        rounds = pipeline.get("rounds", [])
        phase = rounds[-1].get("phases", {}).get("0", {}) if rounds else {}
        status = "FAILED" if phase.get("status") == "FAILED" else "RUNNING"
        active = next((action for action in reversed(phase.get("actions", [])) if action.get("status") == status), None)
        if active:
            label += " · " + capture_action_labels.get(active["name"], active["name"].replace("_", " "))
        elif phase.get("status") == "RUNNING":
            capture = review.get("source_capture_progress", {})
            finishing = capture.get("total", 0) > 0 and capture.get("completed") == capture["total"]
            label += " · " + ("Erfasste Unterseiten zusammenführen" if finishing else capture_action_labels["source_capture"])
    return label if pipeline.get("policy", 1) >= 5 else f"Runde {pipeline['round']} · {label}"
