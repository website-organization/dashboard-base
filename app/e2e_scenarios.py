from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.admin_lead_labels import lead_checks
from app.database import database
from app.mock_run_views import browser_ready
from app.mock_setup import verify_mock_setup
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
            "Portal-Änderung annehmen und veröffentlichen",
            "Vorschau mit und ohne Liveseite löschen",
            "Eigene Daten, Dateien und Veröffentlichungen bereinigen",
        ],
    },
}


def scenario_unavailable(identifier):
    if not browser_ready():
        return "Der Browser-Prüfer ist nicht bereit."
    if identifier == "website-flow":
        try:
            verify_mock_setup(list(database.session.scalars(select(MockSite).order_by(MockSite.slug))))
        except HTTPException as error:
            return error.description
    return None
