step_names = {
    "PREPARE": "Eigenen Testkontakt vorbereiten",
    "INITIAL_BUILD": "Website erstellen und Vorschau prüfen",
    "INITIAL_MAIL": "Echte Vorschau-Mail prüfen",
    "INITIAL_ACCEPT": "Kundenvorschau annehmen",
    "ORDER": "Bestellung ausführen",
    "INVOICE": "Echtes Rechnungs-PDF prüfen; Versand gemockt",
    "PAYMENT": "Gemockte Testzahlung zuordnen",
    "DOMAIN": "Tatsächliche DNS-Konfiguration prüfen",
    "LIVE": "Erste Live-Veröffentlichung prüfen",
    "UPDATE": "Portal-Änderung beauftragen",
    "UPDATED_BUILD": "Geänderte Vorschau erstellen und prüfen",
    "UPDATED_ACCEPT": "Änderung als Kunde annehmen",
    "UPDATED_LIVE": "Veröffentlichte Änderung prüfen",
    "RETIRE_PREVIEW": "Vorschau entfernen und Livewebsite erhalten",
    "CLEANUP": "Eigene Daten und Veröffentlichungen bereinigen",
}
terminal_step_statuses = {"PASSED", "FAILED", "CANCELLED"}
active_step_statuses = {"RUNNING", "WAITING", "RETRYING"}
short_case_plans = {
    "website-preview-flow": ["PREPARE", "INITIAL_BUILD", "INITIAL_MAIL", "INITIAL_ACCEPT"],
    "website-update-flow": ["PREPARE", "INITIAL_BUILD", "INITIAL_MAIL", "INITIAL_ACCEPT", "UPDATE", "UPDATED_BUILD", "UPDATED_ACCEPT"],
}
website_scenarios = ("website-flow", *short_case_plans)


def website_scenario(report):
    value = report.get("scenario", "website-flow") if isinstance(report, dict) else None
    if not isinstance(value, str) or value not in website_scenarios:
        raise ValueError("Bekannter zugeordneter Website-Testablauf erforderlich")
    return value


def case_step_plan(slug, scenario="website-flow"):
    if not isinstance(slug, str) or slug not in {"target-mock-site-01", "target-mock-site-02"}:
        raise ValueError("Eigene fest zugeordnete Mock-Website erforderlich")
    website_scenario({"scenario": scenario})
    if scenario in short_case_plans:
        return list(short_case_plans[scenario])
    return [key for key in step_names if key != "CLEANUP" and (key != "RETIRE_PREVIEW" or slug.endswith("-01"))]


def next_case_step(slug, current, supplied, scenario):
    full = case_step_plan(slug)
    selected = case_step_plan(slug, scenario)
    if current not in selected:
        raise ValueError("Aktueller Schritt gehört nicht zum gewählten eigenen Ablauf")
    original_index, selected_index = full.index(current) + 1, selected.index(current) + 1
    expected = full[original_index] if original_index < len(full) else "COMPLETE"
    if supplied != expected:
        raise ValueError("Unveränderter ursprünglicher Folgeschritt erforderlich")
    return selected[selected_index] if selected_index < len(selected) else "COMPLETE"


def step_mode(stage):
    return "MOCKED" if stage == "PAYMENT" else "PARTIAL_MOCK" if stage == "INVOICE" else "REAL"
