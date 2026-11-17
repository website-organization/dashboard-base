interactive_slug = "target-mock-site-03"
interactive_username = "interactive-tests-freelancer"
interactive_definition = {
    "name": "target_mock_site_03",
    "contact_person": "target_mock_site_03 · Lina Beispiel",
    "email": "bievjucs.websites+target-mock-03@gmail.com",
    "phone_number": "+49 0000 000003",
}
interactive_terminal = frozenset({"PASSED", "REJECTED", "FAILED", "CANCELLED"})
interactive_branches = ("NOT_SUITABLE", "REJECTED", "DIRECT_APPROVAL", "CHANGES")
interactive_transitions = {
    "PREPARE": {"LEAD"},
    "LEAD": {"INITIAL_BUILD"},
    "INITIAL_BUILD": {"ADMIN_REVIEW", "UPDATE_REPLY"},
    "ADMIN_REVIEW": {"INITIAL_BUILD", "INITIAL_MAIL", "UPDATE_REPLY"},
    "INITIAL_MAIL": {"INITIAL_ACCEPT"},
    "INITIAL_ACCEPT": {"ORDER"},
    "ORDER": {"INVOICE"},
    "INVOICE": {"PAYMENT"},
    "PAYMENT": {"DOMAIN"},
    "DOMAIN": {"LIVE"},
    "LIVE": {"UPDATE"},
    "UPDATE": {"UPDATED_BUILD", "COMPLETE"},
    "UPDATED_BUILD": {"UPDATED_REVIEW", "UPDATE_REPLY"},
    "UPDATE_REPLY": {"INITIAL_BUILD", "UPDATED_BUILD", "UPDATE_REPLY"},
    "UPDATED_REVIEW": {"UPDATED_BUILD", "UPDATED_ACCEPT"},
    "UPDATED_ACCEPT": {"UPDATED_LIVE"},
    "UPDATED_LIVE": {"UPDATE"},
}
interactive_steps = {
    "PREPARE": ("Testlead zuweisen", "ADMIN"),
    "LEAD": ("Mock-Freelancer bearbeitet den Lead", "FREELANCER"),
    "INITIAL_BUILD": ("Demo wird vorbereitet", "SYSTEM"),
    "ADMIN_REVIEW": ("Demo vorbereitet – Wartet auf Admin", "ADMIN"),
    "INITIAL_MAIL": ("Vorschau-Mail speichern; externen Versand simulieren", "SYSTEM"),
    "INITIAL_ACCEPT": ("Kunde prüft und akzeptiert die Vorschau", "CUSTOMER"),
    "ORDER": ("Kunde bestellt und fordert die Rechnung an", "CUSTOMER"),
    "INVOICE": ("Tatsächliche Rechnung und PDF prüfen", "SYSTEM"),
    "PAYMENT": ("Testzahlung simulieren und zuordnen", "ADMIN"),
    "DOMAIN": ("Feste Testdomain tatsächlich prüfen", "CUSTOMER"),
    "LIVE": ("Erste HTTPS-Liveseite prüfen", "SYSTEM"),
    "UPDATE": ("Kunde beauftragt eine Promptänderung", "CUSTOMER"),
    "UPDATED_BUILD": ("Promptänderung wird vorbereitet", "SYSTEM"),
    "UPDATE_REPLY": ("Kundenrückfrage zur Änderung beantworten", "CUSTOMER"),
    "UPDATED_REVIEW": ("Admin prüft die geänderte Vorschau", "ADMIN"),
    "UPDATED_ACCEPT": ("Kunde nimmt die Änderung an", "CUSTOMER"),
    "UPDATED_LIVE": ("Veröffentlichte Änderung prüfen", "SYSTEM"),
    "COMPLETE": ("Fachlicher Durchlauf abgeschlossen", "SYSTEM"),
}


def interactive_control(report):
    control = report.get("interactive") if isinstance(report, dict) else None
    if not isinstance(control, dict):
        return None
    if control.get("mode") not in {"INTERACTIVE", "AUTOMATIC"}:
        raise ValueError("Bekannte interaktive Teststeuerung erforderlich")
    return control
