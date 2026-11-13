from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.admin_lead_labels import lead_checks
from app.database import database
from app.e2e_readiness import website_runtime_unavailable
from app.mock_catalog import mock_definitions
from app.mock_run_views import browser_ready
from app.mock_setup import verify_mock_setup
from app.mock_step_plan import case_step_plan, step_names, website_scenarios
from app.models import MockSite

scenarios = {
    "lead-flow": {
        "name": "Freelancer → Admin",
        "group": "lead-management",
        "group_name": "Leadbearbeitung",
        "description": "Desktop-Entwürfe und Speichern, mobile Entscheidungen/Rückgängig und Adminübernahme mit eigenen Kontakten.",
        "steps": [*lead_checks.values(), "Ablehnung erzeugt keinen Kunden", "Eigene Kontakte und Zugänge bereinigen"],
    },
    "website-flow": {
        "name": "Website-Gesamttest",
        "group": "website-lifecycle",
        "group_name": "Website-Ablauf",
        "description": "Zwei eigene Testkunden von der Erstellung bis zur Portal-Änderung und Vorschau-Löschung prüfen.",
        "steps": [
            "Eigene Testkontakte vorbereiten",
            "Erstellung und Vorschau prüfen",
            "Echte Vorschau-Mail prüfen",
            "Kundenannahme und Bestellung",
            "Rechnungs-PDF prüfen; Rechnungsversand gemockt",
            "Zahlungsbewertung gemockt",
            "DNS und tatsächliche Live-Veröffentlichung",
            "Portal-Änderung mit Bild und Video annehmen und veröffentlichen",
            "Vorschau mit und ohne Liveseite löschen",
            "Eigene Daten, Dateien und Veröffentlichungen bereinigen",
        ],
    },
}
for identifier, name, description in [
    (
        "website-preview-flow",
        "Vorschau erstellen und annehmen",
        "Zwei eigene Testkunden erhalten eine echte Vorschau-Mail und nehmen ihre Vorschau an.",
    ),
    (
        "website-update-flow",
        "Portal-Änderung erstellen und annehmen",
        "Zwei eigene Testkunden ändern ihre angenommene Vorschau mit Bild- und Videoanhang und nehmen die neue Fassung an.",
    ),
]:
    scenarios[identifier] = {
        "name": name,
        "group": "website-lifecycle",
        "group_name": "Website-Ablauf",
        "description": description + " Ohne Bestellung, Rechnung oder Zahlung; eigene Daten und Vorschauen anschließend bereinigen.",
        "steps": [step_names[stage] for stage in [*case_step_plan("target-mock-site-01", identifier), "CLEANUP"]],
    }


def scenario_unavailable(identifier):
    if not browser_ready():
        return "Der Browser-Prüfer ist nicht bereit."
    if identifier in website_scenarios:
        try:
            records = list(database.session.scalars(select(MockSite).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)))
            verify_mock_setup(records, require_freelancer=False)
        except HTTPException as error:
            return error.description
        return website_runtime_unavailable()
    return None
