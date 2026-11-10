const labels: Record<string, string> = {
  QUEUED: "Eingeplant",
  RUNNING: "Läuft",
  RESETTING: "Wird zurückgesetzt",
  PASSED: "Bestanden und zurückgesetzt",
  FAILED: "Fehlgeschlagen und zurückgesetzt",
  PREPARE: "Testkontakt vorbereiten",
  INITIAL_BUILD: "Website erstellen und Vorschau prüfen",
  INITIAL_MAIL: "Erste Vorschau-Mail prüfen",
  INITIAL_ACCEPT: "Vorschau annehmen und sperren",
  ORDER: "Bestellung ausführen",
  INVOICE: "Rechnung erzeugen und PDF prüfen",
  PAYMENT: "Kontrollierte Testzahlung zuordnen",
  DOMAIN: "Echte DNS-Konfiguration prüfen",
  LIVE: "Live-Veröffentlichung prüfen",
  UPDATE: "Änderung im Kundenportal beauftragen",
  UPDATED_BUILD: "Neue Vorschau erstellen und prüfen",
  UPDATED_ACCEPT: "Änderung annehmen",
  UPDATED_LIVE: "Veröffentlichte Änderung prüfen",
  RETIRE_PREVIEW: "Vorschau entfernen und Livewebsite erhalten",
  COMPLETE: "Geschäftsablauf abgeschlossen",
  RESET_DOMAIN: "Test-Livedomain abschalten",
  RESET_FILES: "Eigene Website-Dateien zurücksetzen",
  RESET_CI: "Abschluss der Veröffentlichungen abwarten",
  RESET_PREVIEW: "Testvorschau und Pakete entfernen",
  RESET_DATABASE: "Eigene Testaufträge bereinigen",
  RESET_COMPLETE: "Testkontakt wiederhergestellt",
  ADMIN_CANCELLED: "Vom Admin beendet",
  WORKER_INTERRUPTED: "Nach unterbrochener Verarbeitung sicher zurücksetzen",
  MOCK_PREVIEW_RETIREMENT_FAILED: "Vorschau-Löschprüfung fehlgeschlagen; eigene Testdaten werden zurückgesetzt",
  MOCK_WEBSITE_CI_FAILED: "Website-CI fehlgeschlagen; eigene Testdaten zurückgesetzt",
};

export function mockLabel(value: string): string {
  return labels[value] ?? value;
}

export function activeMockRun(status: string): boolean {
  return ["QUEUED", "RUNNING", "RESETTING"].includes(status);
}
