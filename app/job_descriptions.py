from app.job_status_labels import status_labels as status_labels
from app.website_pipeline_phases import phase_label, phase_order

kind_labels = {
    "E2E_SEQUENCE": "E2E-Auswahl nacheinander ausführen",
    "BUILD": "Website erstellen",
    "UPDATE": "Website ändern",
    "PREVIEW": "Vorschau prüfen",
    "MAIL": "Kundennachricht versenden",
    "INVOICE": "Rechnung erstellen",
    "PUBLISH": "Website veröffentlichen",
    "DEMO_CLEANUP": "Vorschau entfernen",
    "PAYMENT_MATCH": "Zahlung zuordnen",
    "BANK_SYNC": "Bankumsätze abrufen",
    "MAIL_SYNC": "Postfach abgleichen",
    "MAIL_RECEIVE": "Nachricht prüfen",
    "HOSTING_SYNC": "Hosting überwachen",
    "WEBSITE_HEALTH": "Website-Healthcheck",
    "SYSTEM_MAIL": "Systemmeldung versenden",
    "WEBSITE_FORM_MAIL": "Kontaktformular-Nachricht versenden",
    "ADMIN_TEST": "Admin-Test ausführen",
    "MOCK_RUN": "Website-Gesamttest ausführen",
}
wait_labels = {
    "WEBSITE_PREVIEW_PENDING": "Die Live-Arbeitsvorschau wird gestartet",
    "ITERATION_BROWSER_PENDING": "Die aktuelle Live-Vorschau wird anhand der Seitenpläne mit Playwright geprüft",
    "TECHNICAL_CLEANUP_PENDING": "Technische Bereinigung wartet auf die Fortsetzung ihrer Subschleife",
    "E2E_RUNTIME_PENDING": "Wartet auf frühere Tests und deren Bereinigung",
    "E2E_CHILD_PENDING": "Wartet auf den zugeordneten Test und dessen Bereinigung",
    "E2E_PREREQUISITE_PENDING": "Wartet auf die Voraussetzungen des nächsten E2E-Tests",
    "ADMIN_LEAD_BROWSER_PENDING": "Wartet auf die Browserprüfung des Lead-Ablaufs",
    "ADMIN_LEAD_BROWSER_UNAVAILABLE": "Browser-Runner für die Lead-Prüfung ist nicht verfügbar",
    "ADMIN_LEAD_CLEANUP_PENDING": "Wartet auf die Bereinigung des Lead-Tests",
    "MOCK_BROWSER_PENDING": "Wartet auf die Browserprüfung des Gesamttests",
    "MOCK_SCENARIO_PENDING": "Wartet auf den nächsten Testschritt",
    "PUBLICATION_PENDING": "Wartet auf die Veröffentlichung durch den Workflow",
    "ACCEPTANCE_PREREQUISITES_PENDING": "Wartet auf Voraussetzungen der abschließenden Browserprüfung",
    "SOURCE_INTERACTIONS_PENDING": "Originalinteraktionen werden vollständig erfasst",
    "UPDATE_REFERENCE_CAPTURE_PENDING": "Referenzansichten für die Änderung werden erfasst",
    "UPDATE_INTERACTIONS_PENDING": "Referenzinteraktionen für die Änderung werden erfasst",
    "SOURCE_FUNCTIONS_PENDING": "Originalfunktionen und Darstellung werden automatisch geprüft",
    "ACCEPTANCE_CORRECTION_PENDING": "Automatische Korrektur der erkannten Website-Befunde läuft",
    "SOURCE_AUDIT_PENDING": "Originalseiten werden automatisch auf Desktop und Mobil gerendert und abgeglichen",
    "SOURCE_AUDIT_DEPENDENCIES": "Beobachtete Originaldateien gesichert; Originalseite wird erneut abgeglichen",
    "HEALTH_BUSY": "Eine Website-Prüfung läuft bereits",
    "PAYMENT_BUSY": "Eine Zahlungsprüfung läuft bereits",
    "DOMAIN_BUSY": "Ein Domain-Auftrag läuft bereits",
    "DOMAIN_DNS_PENDING": "Wartet auf die DNS-Übernahme",
    "DOMAIN_DEPLOYMENT_PENDING": "Wartet auf die Übernahme durch den Hostingserver",
    "DOMAIN_TLS_PENDING": "Wartet auf das HTTPS-Zertifikat",
    "UPDATE_BUSY": "Ein anderer Website-Auftrag läuft bereits",
    "UPDATE_ORDER_PENDING": "Wartet auf einen früheren Änderungsauftrag",
    "DEMO_WORKFLOW_PENDING": "Wartet auf den Vorschau-Workflow",
    "DEMO_WORKFLOW_REGISTRATION_PENDING": "Wartet auf die Registrierung des Vorschau-Workflows",
    "HOSTING_CAPACITY_PENDING": "Wartet auf geeignete Hostingkapazität",
    "HOSTING_MEASUREMENT_PENDING": "Wartet auf aktuelle Hosting-Messungen",
}
stage_labels = {
    "SOURCE_CAPTURE": "Originalseiten, Sprachen und Texte werden erfasst",
    "SOURCE_RESOURCES": "Referenzierte Originaldateien werden gesichert",
    "SOURCE_FILES_READY": "Originaldateien gesichert und fehlende Dateien dokumentiert",
    "SOURCE_AUDIT": "Originalseiten werden im Browser unabhängig gegen den erfassten Bestand geprüft",
    "SOURCE_DOM_READY": "Originalansichten erfasst; Befunde werden für den Nachbauplan ausgewertet",
    "SOURCE_MAPS_READY": "Originalkarten mit ihren ursprünglichen Datenebenen und Standortinformationen gesichert",
    "ORIGINAL_CATALOGUING": "Originalpositionen und Herkunftsbelege werden zusammengeführt",
    "ORIGINAL_CATALOGUED": "Originalpositionen erfasst; vollständige Prüfung und Nachbauplan stehen noch aus",
    "SOURCE_IMAGES_READY": "Originalbilder gesichert",
    "SOURCE_VARIANTS": "Authentische Originalbildvarianten werden auf Inhalt, Identität und Schärfe geprüft",
    "VARIANTS_READY": "Geeignete Originalbildvarianten geprüft und gesichert",
    "SOURCE_IMAGE_INFO": "Informationen aus Originalgrafiken werden erfasst",
    "IMAGE_INFO_READY": "Original-Bildinformationen erfasst",
    "FUNCTIONS_PLANNING": "Browserprüfung der erzeugten Website wird vorbereitet",
    "BUILDING": "Konkrete Vorschau-Version wird gebaut",
    "PENDING": "Website-Auftrag eingereiht",
    "SOURCE_READY": "Ausgangswebsite eingelesen",
    "SOURCE_MEDIA": "Originalbilder werden vorbereitet",
    "SOURCE_MEDIA_READY": "Originalbilder für die Website vorbereitet",
    "SOURCE_DOWNLOADS": "Originaldownloads werden vorbereitet",
    "DOWNLOADS_READY": "Originaldownloads für die Website vorbereitet",
    "FUNCTIONS_PLANNED": "Prüfung der Originalfunktionen vorbereitet",
    "GENERATING": "Website-Abschnitte werden erstellt",
    "GENERATED": "Website-Dateien erzeugt",
    "PREPARED": "Website-Prüfungen abgeschlossen",
    "PUSHED": "Website-Änderung veröffentlicht",
    "REPAIR_PENDING": "Website-Prüfungsfehler werden korrigiert",
    "SOURCE_REVIEW": "Ausgangswebsite muss geklärt werden",
    "VALIDATION_FAILED": "Website-Prüfung benötigt eine Klärung",
    "WAITING_REPLY": "Wartet auf die Antwort des Kunden",
    "UNCHANGED": "Prüfung ohne Dateiänderung abgeschlossen",
}
error_labels = {
    "CodexAuthenticationRequired": "Die ChatGPT-Anmeldung des Website-Agenten muss erneuert werden.",
    "CodexUnavailable": "Der Website-Agent ist nicht verfügbar.",
    "CodexTimeout": "Der Website-Agent hat das Zeitlimit überschritten.",
    "CodexModelUnavailable": "Das eingerichtete Modell ist für den Website-Agenten nicht verfügbar.",
    "CodexUsageLimit": "Der KI-Dienst begrenzt derzeit weitere Anfragen.",
    "AgentFileError": "Die erzeugten Website-Dateien erfüllen die erlaubte Struktur oder Dateigrenzen nicht.",
    "SourceFunctionUnavailable": "Die Funktionen der Ausgangswebsite konnten nicht zuverlässig übernommen werden.",
    "WebsiteInspectionFailed": "Der Durchlauf konnte nicht vollständig ausgeführt werden. Betroffene Phase über Erneut versuchen neu starten.",
    "SiteValidationError": "Die erzeugte Website hat die vorgeschriebene Prüfung nicht bestanden.",
    "BankAuthorizationRequired": "Die Bankanmeldung oder persönliche Bankfreigabe muss geprüft werden.",
    "BankProviderError": "Der Bankabruf konnte nicht abgeschlossen werden.",
    "MailDeliveryUncertain": "Der Versandstatus ist unklar. Zuerst im Mail-Tab mit dem Postfach abgleichen.",
    "MailConfigurationError": "Der Gmail-Zugang fehlt oder ist ungültig.",
    "DomainPublishError": "Die Domainübernahme ist fehlgeschlagen. DNS- und HTTPS-Status prüfen.",
    "LEAD_DECISION_REVOKED": "Die vorherige Freigabe des Leads wurde zurückgenommen.",
    "PREVIEW_REMOVED": "Die Vorschau wurde bewusst entfernt.",
    "DEMO_EXPIRED": "Der Vorschauzeitraum ist abgelaufen.",
    "MANUAL_CANCEL": "Der Auftrag wurde manuell abgebrochen.",
    "MOCK_RUN_RESET": "Der zugehörige Testlauf wird beendet und bereinigt.",
}


def failure_description(code):
    if not code:
        return None
    return error_labels.get(code, "Die Verarbeitung konnte nicht abgeschlossen werden. Technischen Fehler prüfen: " + code)


def job_step(job, build, review=None):
    from app.job_compact_review import job_review
    from app.job_display_status import displayed_status

    status = displayed_status(job)
    if status == "COMPLETED":
        return "Erstellung und Prüfung abgeschlossen; Websitefehler stehen im Prüfbericht"
    if status == "PENDING":
        if job.paused:
            return "Manuell pausiert"
        if job.wait_reason in wait_labels:
            return wait_labels[job.wait_reason]
        return "Wartet auf den nächsten Versuch" if job.last_error else "Wartet auf die Ausführung"
    if build and status in {"RUNNING", "FAILED"}:
        review = job_review(build) if review is None else review
        pipeline = review.get("pipeline")
        if pipeline:
            if pipeline.get("status") == "BLOCKED":
                return "Pipeline wartet auf Klärung: " + str(pipeline.get("blocked_reason") or "Voraussetzung fehlt")
            index = pipeline.get("phase")
            if type(index) is int and index in phase_order(pipeline):
                return (
                    phase_label(pipeline, index) if pipeline.get("policy", 1) >= 5 else f"Runde {pipeline['round']} · {phase_label(pipeline, index)}"
                )
        stage = review.get("stage", build.status)
        if stage in stage_labels:
            return stage_labels[stage]
    return {"RUNNING": "Verarbeitung läuft", "DONE": "Verarbeitung abgeschlossen", "CANCELLED": "Bewusst beendet"}.get(
        job.status, "Klärung erforderlich"
    )
