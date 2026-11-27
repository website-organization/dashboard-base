steps = [
    ("original_pages", "Originalseiten, Sprachen und Texte erfassen"),
    ("original_resources", "Referenzierte Originaldateien sichern und fehlende Dateien dokumentieren"),
    ("original_images", "Originalbilder sammeln und sichern"),
    ("original_variants", "Größere Originalbildvarianten auf Identität und vollständige Informationen prüfen"),
    ("original_information", "Informationen aus Originalgrafiken erfassen"),
    ("media_quality", "Bildvarianten für die Umsetzung vorbereiten"),
    ("panorama_quality", "Panoramamedien für die Umsetzung vorbereiten"),
    ("original_downloads", "PDFs und weitere Originaldownloads sichern"),
    ("original_maps", "Eingebettete Originalkarten und sämtliche Standortdaten erfassen"),
    ("original_functions", "Originalfunktionen und Zustände inventarisieren"),
    ("original_verification", "Originalseiten im Browser erfassen und mit Rohbestand abgleichen"),
    ("original_positions", "Originalpositionen mit Herkunftsbelegen zusammenführen"),
    ("rebuild_plan", "Nachbauplan und begründete Abweichungen erstellen"),
    ("generation", "Website nach dem gespeicherten Plan generieren"),
    ("formatting", "Formatierung der fertigen Website prüfen"),
    ("static_verification", "Inhalte, Medien und Dateistruktur abgleichen"),
    ("function_planning", "Browserprüfung der erzeugten Website vorbereiten"),
    ("artifact", "Konkrete Vorschau-Version bauen"),
    ("browser_verification", "Darstellung und Funktionen auf Desktop und Mobil prüfen"),
    ("repairs", "Befunde korrigieren und erneut prüfen"),
    ("admin_review", "Vollständig geprüfte Vorschau zur Admin-Abnahme bereitstellen"),
]
events = {
    "SOURCE_CAPTURE": ("original_pages", "RUNNING"),
    "SOURCE_READY": ("original_pages", "PASSED"),
    "SOURCE_RESOURCES": ("original_resources", "RUNNING"),
    "SOURCE_FILES_READY": ("original_resources", "PASSED"),
    "SOURCE_MEDIA": ("original_images", "RUNNING"),
    "SOURCE_IMAGES_READY": ("original_images", "PASSED"),
    "SOURCE_VARIANTS": ("original_variants", "RUNNING"),
    "VARIANTS_READY": ("original_variants", "PASSED"),
    "SOURCE_IMAGE_INFO": ("original_information", "RUNNING"),
    "IMAGE_INFO_READY": ("original_information", "PASSED"),
    "ORIGINAL_INFO_READY": ("original_information", "PASSED"),
    "SOURCE_MEDIA_QUALITY": ("media_quality", "RUNNING"),
    "SOURCE_MEDIA_READY": ("original_images", "PASSED"),
    "SOURCE_MEDIA_PARTIAL": ("original_images", "FAILED"),
    "PANORAMA_QUALITY": ("panorama_quality", "RUNNING"),
    "PANO_RESTORATION": ("panorama_quality", "RUNNING"),
    "PANO_QUALITY_READY": ("panorama_quality", "PASSED"),
    "SOURCE_DOWNLOADS": ("original_downloads", "RUNNING"),
    "DOWNLOADS_READY": ("original_downloads", "PASSED"),
    "ORIG_DOWNLOAD_READY": ("original_downloads", "RUNNING"),
    "ORIG_DOWNLOADS_DONE": ("original_downloads", "PASSED"),
    "SOURCE_INVENTORY": ("original_functions", "RUNNING"),
    "SOURCE_INDEX_READY": ("original_functions", "PASSED"),
    "SOURCE_MAPS_READY": ("original_maps", "PASSED"),
    "SOURCE_AUDIT": ("original_verification", "RUNNING"),
    "SOURCE_DOM_READY": ("original_verification", "PASSED"),
    "SOURCE_AUDIT_READY": ("original_verification", "PASSED"),
    "ORIGINAL_CATALOGUING": ("original_positions", "RUNNING"),
    "ORIGINAL_CATALOGUED": ("original_positions", "PASSED"),
    "REBUILD_PLANNING": ("rebuild_plan", "RUNNING"),
    "REBUILD_PLAN_READY": ("rebuild_plan", "PASSED"),
    "GENERATING": ("generation", "RUNNING"),
    "GENERATED": ("generation", "PASSED"),
    "FORMATTING": ("formatting", "RUNNING"),
    "FORMATTED": ("formatting", "PASSED"),
    "SOURCE_CHECKS": ("static_verification", "RUNNING"),
    "SOURCE_CHECKS_READY": ("static_verification", "PASSED"),
    "FUNCTIONS_PLANNING": ("function_planning", "RUNNING"),
    "FUNCTIONS_PLANNED": ("function_planning", "RUNNING"),
    "BUILDING": ("artifact", "RUNNING"),
    "VALIDATED": ("artifact", "PASSED"),
    "SOURCE_FUNCTIONS": ("browser_verification", "RUNNING"),
    "FUNCTIONS_VERIFIED": ("browser_verification", "PASSED"),
    "REPAIR_PENDING": ("repairs", "RUNNING"),
}


def updated_build_steps(state, stage, now):
    records = dict(state.get("build_steps", {}))
    if state.get("pipeline", {}).get("status") == "PASSED" and records.get("repairs", {}).get("status") == "RUNNING":
        records["repairs"] = {**records["repairs"], "status": "PASSED", "updated_at": now, "finished_at": now}
    selected = events.get(stage)
    if selected is None:
        return records
    key, status = selected
    if stage == "GENERATED" and any(
        entry["phase"] == 2 and entry["action"] == "generation_batch" and not entry.get("resolved_by") for entry in state.get("round_findings", [])
    ):
        status = "FAILED"
    if stage == "FUNCTIONS_PLANNED" and state.get("function_planning", {}).get("complete") is True:
        status = "PASSED"
    previous = records.get(key, {})
    restarting = status == "RUNNING" and previous.get("status") != "RUNNING"
    started = now if restarting else previous.get("started_at")
    records[key] = {
        "status": status,
        "started_at": started,
        "updated_at": now,
        "finished_at": now if status in {"PASSED", "FAILED"} else None,
        "attempts": previous.get("attempts", 0) + int(restarting),
    }
    return records
